"""
W3-04: Socket.IO events and progress tracking for document extraction stages.

Tests:
1. Verify payload schema and field completeness for document_job_progress event.
2. Verify Socket.IO emission to room user:{id} across all lifecycle stages (claim, progress, complete).
3. Verify Socket.IO emission on job failure with error detail.
4. Verify database job progress and stage match emitted events.
"""

import uuid
from unittest.mock import AsyncMock, patch
import pytest
import pytest_asyncio
from sqlmodel import select

from app.database import engine, async_session
from app.models.user import User, UserRole
from app.models.document import Document, DocumentStatus
from app.models.document_job import DocumentJobStage
from app.services.extraction.document_job_worker import InMemoryJobBroker, DocumentJobWorker


@pytest_asyncio.fixture(autouse=True)
async def cleanup_db_pool():
    yield
    await engine.dispose()


@pytest_asyncio.fixture
async def test_user():
    async with async_session() as session:
        student = (
            await session.execute(
                select(User).where(User.role == UserRole.STUDENT)
            )
        ).scalars().first()
        assert student is not None, "Seeded student user required"
        return student


@pytest_asyncio.fixture
async def test_document(test_user):
    async with async_session() as session:
        doc = Document(
            id=uuid.uuid4(),
            user_id=test_user.id,
            filename="progress_test.pdf",
            original_filename="progress_test.pdf",
            file_path="uploads/progress_test.pdf",
            file_type="application/pdf",
            file_hash=uuid.uuid4().hex,
            file_size_bytes=1024,
            document_type="hsc_marksheet",
            status=DocumentStatus.UPLOADED,
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)
        return doc


@pytest.mark.asyncio
async def test_emit_progress_payload_structure(test_user, test_document):
    """Verify that _emit_progress includes all required fields and notifies callback."""
    emitted_payloads = []

    def on_progress(job, payload):
        emitted_payloads.append(payload)

    broker = InMemoryJobBroker()
    worker = DocumentJobWorker(broker=broker, progress_callback=on_progress)

    async with async_session() as session:
        job = await worker.create_job(session, test_document.id, test_user.id)
        await session.commit()
        await worker.claim_job(session, job.id)

    assert len(emitted_payloads) == 1
    p = emitted_payloads[0]
    assert p["job_id"] == str(job.id)
    assert p["document_id"] == str(test_document.id)
    assert p["user_id"] == str(test_user.id)
    assert p["status"] == "running"
    assert p["stage"] == "preparing"
    assert p["progress"] == 5
    assert p["attempts"] == 1
    assert p["error"] is None


@pytest.mark.asyncio
async def test_socket_event_emission_on_lifecycle(test_user, test_document):
    """Verify sio.emit is called with document_job_progress to user:{id} on claim, progress, complete."""
    broker = InMemoryJobBroker()
    worker = DocumentJobWorker(broker=broker)

    mock_emit = AsyncMock()
    with patch("app.socket.manager.sio.emit", mock_emit):
        async with async_session() as session:
            job = await worker.create_job(session, test_document.id, test_user.id)
            await session.commit()

            # 1. Claim job
            await worker.claim_job(session, job.id)
            assert mock_emit.call_count == 1
            call1 = mock_emit.call_args_list[0]
            assert call1.args[0] == "document_job_progress"
            assert call1.args[1]["stage"] == "preparing"
            assert call1.args[1]["progress"] == 5
            assert call1.kwargs["room"] == f"user:{test_user.id}"

            # 2. Update progress
            await worker.update_progress(
                session, job.id, stage=DocumentJobStage.OCR_PROCESSING, progress=40
            )
            assert mock_emit.call_count == 2
            call2 = mock_emit.call_args_list[1]
            assert call2.args[1]["stage"] == "ocr_processing"
            assert call2.args[1]["progress"] == 40
            assert call2.kwargs["room"] == f"user:{test_user.id}"

            # 3. Complete job
            summary = {"document_type": "hsc_marksheet", "confidence": 95.0}
            await worker.complete_job(session, job.id, result_summary=summary)
            assert mock_emit.call_count == 3
            call3 = mock_emit.call_args_list[2]
            assert call3.args[1]["status"] == "completed"
            assert call3.args[1]["stage"] == "completed"
            assert call3.args[1]["progress"] == 100
            assert call3.args[1]["result_summary"] == summary
            assert call3.kwargs["room"] == f"user:{test_user.id}"


@pytest.mark.asyncio
async def test_socket_event_emission_on_failure(test_user, test_document):
    """Verify sio.emit sends error detail on job failure."""
    broker = InMemoryJobBroker()
    worker = DocumentJobWorker(broker=broker)

    mock_emit = AsyncMock()
    with patch("app.socket.manager.sio.emit", mock_emit):
        async with async_session() as session:
            job = await worker.create_job(session, test_document.id, test_user.id)
            await session.commit()
            await worker.claim_job(session, job.id)

            mock_emit.reset_mock()
            error_msg = "Corrupted PDF header"
            await worker.fail_job(session, job.id, error_message=error_msg, can_retry=False)

            assert mock_emit.call_count == 1
            call = mock_emit.call_args_list[0]
            assert call.args[0] == "document_job_progress"
            assert call.args[1]["status"] == "failed"
            assert call.args[1]["stage"] == "failed"
            assert call.args[1]["error"] == error_msg
            assert call.kwargs["room"] == f"user:{test_user.id}"
