"""
Unit and integration tests for DocumentJobBroker, InMemoryJobBroker, and DocumentJobWorker (W3-02).
"""

import uuid
import pytest
import pytest_asyncio
from datetime import datetime
from sqlmodel import select

from app.database import engine, async_session
from app.models.user import User, UserRole
from app.models.document import Document, DocumentStatus
from app.models.document_job import DocumentJobStatus, DocumentJobStage
from app.services.extraction.document_job_worker import (
    InMemoryJobBroker,
    DocumentJobWorker,
)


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
            filename="test_doc.pdf",
            original_filename="test_doc.pdf",
            file_path="uploads/test_doc.pdf",
            file_type="application/pdf",
            file_hash=uuid.uuid4().hex,
            file_size_bytes=1024,
            document_type="ssc_marksheet",
            status=DocumentStatus.UPLOADED,
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)
        return doc


# ─── Unit Tests: InMemoryJobBroker ─────────────────────────────

@pytest.mark.asyncio
async def test_in_memory_broker_enqueue_dequeue():
    broker = InMemoryJobBroker()
    assert broker.qsize() == 0

    job_id = uuid.uuid4()
    await broker.enqueue(job_id)
    assert broker.qsize() == 1

    dequeued = await broker.get_next_job(timeout=0.1)
    assert dequeued == job_id
    assert broker.qsize() == 0


@pytest.mark.asyncio
async def test_in_memory_broker_timeout():
    broker = InMemoryJobBroker()
    dequeued = await broker.get_next_job(timeout=0.05)
    assert dequeued is None


# ─── Integration Tests: DocumentJobWorker Lifecycle ─────────────

@pytest.mark.asyncio
async def test_worker_create_and_claim_job(test_user, test_document):
    broker = InMemoryJobBroker()
    worker = DocumentJobWorker(broker=broker)

    async with async_session() as session:
        job = await worker.create_job(session, test_document.id, test_user.id)
        await session.commit()
        await session.refresh(job)

        assert job.id is not None
        assert job.status == DocumentJobStatus.PENDING
        assert job.stage == DocumentJobStage.QUEUED
        assert job.progress == 0
        assert job.attempts == 0
        assert job.lease_until is None

        # Claim the job
        claimed = await worker.claim_job(session, job.id, lease_seconds=60)
        assert claimed is not None
        assert claimed.status == DocumentJobStatus.RUNNING
        assert claimed.stage == DocumentJobStage.PREPARING
        assert claimed.progress == 5
        assert claimed.attempts == 1
        assert claimed.lease_until is not None
        assert claimed.lease_until.timestamp() > datetime.utcnow().timestamp()

        # Attempt to claim again should return None (not pending)
        second_claim = await worker.claim_job(session, job.id)
        assert second_claim is None


@pytest.mark.asyncio
async def test_worker_update_progress(test_user, test_document):
    broker = InMemoryJobBroker()
    worker = DocumentJobWorker(broker=broker)

    async with async_session() as session:
        job = await worker.create_job(session, test_document.id, test_user.id)
        await session.commit()
        await worker.claim_job(session, job.id)

        # Update progress
        updated = await worker.update_progress(
            session,
            job.id,
            stage=DocumentJobStage.OCR_PROCESSING,
            progress=45,
            lease_seconds=90,
        )
        assert updated is not None
        assert updated.stage == DocumentJobStage.OCR_PROCESSING
        assert updated.progress == 45
        assert updated.lease_until is not None


@pytest.mark.asyncio
async def test_worker_complete_job(test_user, test_document):
    broker = InMemoryJobBroker()
    worker = DocumentJobWorker(broker=broker)

    async with async_session() as session:
        job = await worker.create_job(session, test_document.id, test_user.id)
        await session.commit()
        await worker.claim_job(session, job.id)

        summary = {"confidence": 92.5, "engine": "PyMuPDF text layer"}
        completed = await worker.complete_job(session, job.id, result_summary=summary)

        assert completed is not None
        assert completed.status == DocumentJobStatus.COMPLETED
        assert completed.stage == DocumentJobStage.COMPLETED
        assert completed.progress == 100
        assert completed.finished_at is not None
        assert completed.lease_until is None
        assert completed.result_summary == summary


@pytest.mark.asyncio
async def test_worker_fail_job_retry_logic(test_user, test_document):
    broker = InMemoryJobBroker()
    worker = DocumentJobWorker(broker=broker)

    async with async_session() as session:
        job = await worker.create_job(session, test_document.id, test_user.id)
        await session.commit()

        # Claim attempt 1
        await worker.claim_job(session, job.id)
        # Fail with retry enabled (attempt 1 of 3)
        failed_1 = await worker.fail_job(session, job.id, "Transient OCR timeout", can_retry=True)
        assert failed_1.status == DocumentJobStatus.PENDING
        assert failed_1.stage == DocumentJobStage.QUEUED
        assert failed_1.attempts == 1
        assert failed_1.error == "Transient OCR timeout"

        # Claim attempt 2
        await worker.claim_job(session, job.id)
        # Fail without retry (e.g. fatal mismatch)
        failed_fatal = await worker.fail_job(session, job.id, "Fatal type mismatch", can_retry=False)
        assert failed_fatal.status == DocumentJobStatus.FAILED
        assert failed_fatal.stage == DocumentJobStage.FAILED
        assert failed_fatal.finished_at is not None


@pytest.mark.asyncio
async def test_worker_submit_job_and_lifecycle(test_user, test_document):
    broker = InMemoryJobBroker()
    worker = DocumentJobWorker(broker=broker)

    async with async_session() as session:
        job = await worker.submit_job(session, test_document.id, test_user.id)
        assert job.id is not None
        assert broker.qsize() == 1

        next_job_id = await broker.get_next_job(timeout=0.1)
        assert next_job_id == job.id

    # Test worker start and stop
    await worker.start()
    assert worker._worker_task is not None
    assert not worker._worker_task.done()

    await worker.stop()
    assert worker._worker_task is None
