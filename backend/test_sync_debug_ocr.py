"""
W3-07: Synchronous debug OCR endpoint contract.

Validates that POST /documents/{id}/process-ocr remains available as a synchronous
endpoint for test fixtures and debug tools:
1. Rejects unauthenticated requests with 401.
2. Rejects non-existent document IDs with 404.
3. Rejects unauthorized access across users with 403.
4. Executes OCR synchronously and returns ProcessOCRResponse (HTTP 200, recommendation="EXTRACTED").
"""

import uuid
import pytest
import pytest_asyncio
from unittest.mock import patch
from httpx import ASGITransport, AsyncClient
from sqlmodel import select

from app.main import app
from app.database import engine, async_session
from app.models.user import User, UserRole
from app.models.document import Document, DocumentStatus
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
async def other_user_fixture():
    async with async_session() as session:
        other_user = (
            await session.execute(
                select(User).where(User.role == UserRole.MENTOR)
            )
        ).scalars().first()
        assert other_user is not None, "Seeded mentor required"

    token = create_access_token(user_id=other_user.id, role=other_user.role.value)
    return {
        "user": other_user,
        "headers": {"Authorization": f"Bearer {token}"},
    }


@pytest_asyncio.fixture
async def temp_document(student_fixture, tmp_path):
    user_id = student_fixture["user"].id
    doc_file = tmp_path / "test_debug_doc.pdf"
    doc_file.write_bytes(b"%PDF-1.4 test synthetic content")

    async with async_session() as session:
        doc = Document(
            id=uuid.uuid4(),
            user_id=user_id,
            filename=f"test_debug_{uuid.uuid4().hex[:6]}.pdf",
            original_filename="test_debug.pdf",
            file_path=str(doc_file),
            file_type="application/pdf",
            file_hash=uuid.uuid4().hex,
            file_size_bytes=len(b"%PDF-1.4 test synthetic content"),
            document_type="ssc_marksheet",
            status=DocumentStatus.UPLOADED,
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)
        return doc


@pytest.mark.asyncio
async def test_sync_debug_ocr_unauthenticated_401():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Missing credentials -> 403 or 401
        res_no_token = await client.post(
            f"/api/v1/documents/{uuid.uuid4()}/process-ocr",
            headers={"Origin": "http://localhost:3000"},
        )
        assert res_no_token.status_code in (401, 403)

        # Invalid token -> 401 Unauthorized
        res_invalid = await client.post(
            f"/api/v1/documents/{uuid.uuid4()}/process-ocr",
            headers={"Authorization": "Bearer invalid.token", "Origin": "http://localhost:3000"},
        )
        assert res_invalid.status_code == 401


@pytest.mark.asyncio
async def test_sync_debug_ocr_nonexistent_404(student_fixture):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/documents/{uuid.uuid4()}/process-ocr",
            headers=student_fixture["headers"],
        )
    assert res.status_code == 404
    assert "Document not found" in res.json()["detail"]


@pytest.mark.asyncio
async def test_sync_debug_ocr_forbidden_403(other_user_fixture, temp_document):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/documents/{temp_document.id}/process-ocr",
            headers=other_user_fixture["headers"],
        )
    assert res.status_code == 403
    assert "Access denied" in res.json()["detail"]


@pytest.mark.asyncio
async def test_sync_debug_ocr_synchronous_success_200(student_fixture, temp_document):
    mock_pipeline_result = {
        "documentType": "ssc_marksheet",
        "confidence": 95,
        "schemaVersion": "1.0",
        "fields": {
            "candidateName": "Test Student",
            "percentage": "88.50",
            "result": "PASS",
        },
        "metadata": {
            "source": "text_layer",
            "rawText": "Test Student SSC Marksheet 88.50 PASS",
            "extractorModel": "PyMuPDF text layer",
        },
        "documentMatch": True,
    }

    transport = ASGITransport(app=app)
    with patch("app.routers.documents.extraction_pipeline.process_document", return_value=mock_pipeline_result):
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.post(
                f"/api/v1/documents/{temp_document.id}/process-ocr",
                headers=student_fixture["headers"],
            )

    assert res.status_code == 200, res.text
    data = res.json()
    assert data["document_id"] == str(temp_document.id)
    assert data["document_type"] == "ssc_marksheet"
    assert data["recommendation"] == "EXTRACTED"
    assert "candidateName" in data["extracted_fields"]["fields"]

    # Verify synchronous DB update
    async with async_session() as session:
        updated = (
            await session.execute(
                select(Document).where(Document.id == temp_document.id)
            )
        ).scalar_one()
        assert updated.status == DocumentStatus.EXTRACTION_COMPLETED
        assert updated.extracted_fields["fields"]["candidateName"] == "Test Student"
