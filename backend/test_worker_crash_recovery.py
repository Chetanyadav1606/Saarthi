"""
W3-05: Worker crash recovery and lease-based retry for document extraction worker.

Tests:
1. Recovers stale RUNNING jobs with attempts < max_attempts by re-queueing to PENDING.
2. Fails stale RUNNING jobs that reached max_attempts and marks document FAILED.
3. Startup crash recovery runs automatically on worker.start().
"""

import uuid
from datetime import datetime, timedelta
import pytest
import pytest_asyncio
from sqlmodel import select

from app.database import engine, async_session
from app.models.user import User, UserRole
from app.models.document import Document, DocumentStatus
from app.models.document_job import DocumentJob, DocumentJobStatus, DocumentJobStage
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
            filename=f"recovery_{uuid.uuid4().hex[:6]}.pdf",
            original_filename="recovery.pdf",
            file_path="uploads/recovery.pdf",
            file_type="application/pdf",
            file_hash=uuid.uuid4().hex,
            file_size_bytes=1024,
            document_type="ssc_marksheet",
            status=DocumentStatus.PROCESSING,
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)
        return doc


@pytest.mark.asyncio
async def test_recover_stale_running_job_with_retries_remaining(test_user, test_document):
    """A crashed worker job with expired lease and remaining attempts is restored to PENDING."""
    broker = InMemoryJobBroker()
    worker = DocumentJobWorker(broker=broker)

    past_time = datetime.utcnow() - timedelta(minutes=5)
    async with async_session() as session:
        stale_job = DocumentJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            user_id=test_user.id,
            status=DocumentJobStatus.RUNNING,
            stage=DocumentJobStage.OCR_PROCESSING,
            progress=30,
            attempts=1,
            max_attempts=3,
            lease_until=past_time,
            started_at=past_time,
        )
        session.add(stale_job)
        await session.commit()

        # Run recovery
        recovered = await worker.recover_stale_jobs(session)
        assert recovered >= 1

        # Check job status in DB
        refreshed_job = (
            await session.execute(select(DocumentJob).where(DocumentJob.id == stale_job.id))
        ).scalars().first()
        assert refreshed_job is not None
        assert refreshed_job.status == DocumentJobStatus.PENDING
        assert refreshed_job.stage == DocumentJobStage.QUEUED
        assert refreshed_job.lease_until is None

        # Check that job was re-enqueued to broker
        assert broker.qsize() >= 1
        dequeued_ids = []
        while broker.qsize() > 0:
            job_id = await broker.get_next_job(timeout=0.1)
            if job_id:
                dequeued_ids.append(job_id)
        assert stale_job.id in dequeued_ids


@pytest.mark.asyncio
async def test_recover_stale_running_job_exhausted_retries(test_user, test_document):
    """A crashed worker job with expired lease whose attempts reached max_attempts is marked FAILED."""
    broker = InMemoryJobBroker()
    worker = DocumentJobWorker(broker=broker)

    past_time = datetime.utcnow() - timedelta(minutes=10)
    async with async_session() as session:
        exhausted_job = DocumentJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            user_id=test_user.id,
            status=DocumentJobStatus.RUNNING,
            stage=DocumentJobStage.EXTRACTING,
            progress=75,
            attempts=3,
            max_attempts=3,
            lease_until=past_time,
            started_at=past_time,
        )
        session.add(exhausted_job)
        await session.commit()

        # Run recovery
        await worker.recover_stale_jobs(session)

        # Check job status
        refreshed_job = (
            await session.execute(select(DocumentJob).where(DocumentJob.id == exhausted_job.id))
        ).scalars().first()
        assert refreshed_job is not None
        assert refreshed_job.status == DocumentJobStatus.FAILED
        assert refreshed_job.stage == DocumentJobStage.FAILED
        assert refreshed_job.finished_at is not None
        assert "maximum retry attempts exceeded" in refreshed_job.error

        # Check document status
        refreshed_doc = (
            await session.execute(select(Document).where(Document.id == test_document.id))
        ).scalars().first()
        assert refreshed_doc is not None
        assert refreshed_doc.status == DocumentStatus.FAILED
        assert "maximum retry attempts exceeded" in refreshed_doc.rejection_reason


@pytest.mark.asyncio
async def test_worker_start_runs_crash_recovery_automatically(test_user, test_document):
    """Starting the worker runs crash recovery and re-queues stale jobs automatically."""
    broker = InMemoryJobBroker()
    worker = DocumentJobWorker(broker=broker)

    past_time = datetime.utcnow() - timedelta(minutes=5)
    async with async_session() as session:
        stale_job = DocumentJob(
            id=uuid.uuid4(),
            document_id=test_document.id,
            user_id=test_user.id,
            status=DocumentJobStatus.RUNNING,
            stage=DocumentJobStage.PREPARING,
            progress=10,
            attempts=1,
            max_attempts=3,
            lease_until=past_time,
            started_at=past_time,
        )
        session.add(stale_job)
        await session.commit()

    try:
        # Starting worker triggers recovery
        await worker.start()

        # Broker should now contain the recovered job
        async with async_session() as session:
            refreshed_job = (
                await session.execute(select(DocumentJob).where(DocumentJob.id == stale_job.id))
            ).scalars().first()
            # Job was either re-queued to PENDING or picked up by worker to RUNNING
            assert refreshed_job.status in (DocumentJobStatus.PENDING, DocumentJobStatus.RUNNING)
    finally:
        await worker.stop()
