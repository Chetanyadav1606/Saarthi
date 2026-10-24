"""
Asynchronous Document Job Queue, Broker Interface, and Worker Service (W3-02 / P3.2).

Architecture:
- DocumentJobBroker: Abstract broker interface (supports in-memory queue now, Celery/Redis later).
- InMemoryJobBroker: Process-local async queue broker for single-worker deployment.
- DocumentJobWorker: Handles job lifecycle (create, claim, progress, complete, fail) and background execution.
"""

import os
import uuid
import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session
from app.models.document import Document, DocumentStatus
from app.models.document_job import DocumentJob, DocumentJobStatus, DocumentJobStage
from app.services.extraction.extraction_pipeline import extraction_pipeline
from app.services.extraction.extraction_schemas import is_compatible_type

logger = logging.getLogger(__name__)


# Maps classifier output types to canonical document_type values
_TYPE_NORMALIZE = {
    "ssc": "ssc_marksheet",
    "hsc": "hsc_marksheet",
    "lc": None,
    "leaving_certificate": None,
    "aadhaar": "aadhaar",
}


def _normalize_extracted_type(extracted_type: str, original_type: str = "") -> str:
    canonical = _TYPE_NORMALIZE.get(extracted_type)
    if canonical is not None:
        return canonical
    if extracted_type in ("lc", "leaving_certificate"):
        if original_type in ("ssc_leaving_certificate", "hsc_leaving_certificate"):
            return original_type
        if original_type and original_type in ("ssc_marksheet", "hsc_marksheet"):
            return original_type
        return "ssc_leaving_certificate"
    return extracted_type


def _format_engine_name(source: Optional[str], model_name: Optional[str] = "") -> str:
    s = (source or "").lower()
    m = (model_name or "").lower()
    if "pymupdf" in s or "text-layer" in s:
        return "PyMuPDF text layer"
    if "glm" in s or "glm" in m:
        return "GLM-OCR + Qwen 2.5"
    elif "paddle" in s or "paddle" in m:
        return "PaddleOCR + Qwen 2.5"
    elif "tesseract" in s or "tesseract" in m:
        return "Tesseract OCR"
    elif "vlm" in s or "vlm" in m:
        return f"VLM ({model_name})" if model_name else "VLM"
    if source and model_name:
        return f"{source} ({model_name})"[:64]
    return (source or "GLM-OCR + Qwen 2.5")[:64]


class DocumentJobBroker(ABC):
    """Abstract interface for document job queuing."""

    @abstractmethod
    async def enqueue(self, job_id: uuid.UUID) -> None:
        """Enqueue a job ID for processing."""
        pass

    @abstractmethod
    async def get_next_job(self, timeout: float = 1.0) -> Optional[uuid.UUID]:
        """Retrieve next job ID or None if queue is empty after timeout."""
        pass

    @abstractmethod
    def qsize(self) -> int:
        """Return number of pending jobs in queue."""
        pass


class InMemoryJobBroker(DocumentJobBroker):
    """In-memory asyncio queue broker for single-worker execution."""

    def __init__(self):
        self._queue: asyncio.Queue[uuid.UUID] = asyncio.Queue()

    async def enqueue(self, job_id: uuid.UUID) -> None:
        await self._queue.put(job_id)

    async def get_next_job(self, timeout: float = 1.0) -> Optional[uuid.UUID]:
        try:
            return await asyncio.wait_for(self._queue.get(), timeout=timeout)
        except (asyncio.TimeoutError, TimeoutError):
            return None

    def qsize(self) -> int:
        return self._queue.qsize()


class DocumentJobWorker:
    """Worker service that orchestrates document job lifecycle and async processing."""

    def __init__(self, broker: Optional[DocumentJobBroker] = None, progress_callback: Optional[Any] = None):
        self.broker: DocumentJobBroker = broker or InMemoryJobBroker()
        self.progress_callback = progress_callback
        self._worker_task: Optional[asyncio.Task] = None
        self._stop_event: asyncio.Event = asyncio.Event()

    async def create_job(
        self,
        session: AsyncSession,
        document_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> DocumentJob:
        """Create a new job in PENDING state."""
        job = DocumentJob(
            document_id=document_id,
            user_id=user_id,
            status=DocumentJobStatus.PENDING,
            stage=DocumentJobStage.QUEUED,
            progress=0,
            attempts=0,
        )
        session.add(job)
        await session.flush()
        return job

    async def claim_job(
        self,
        session: AsyncSession,
        job_id: uuid.UUID,
        lease_seconds: int = 120,
    ) -> Optional[DocumentJob]:
        """
        Claim a pending job for processing, incrementing attempts and setting lease_until.
        Returns None if job doesn't exist or is not pending.
        """
        result = await session.execute(
            select(DocumentJob).where(DocumentJob.id == job_id)
        )
        job = result.scalars().first()
        if not job or job.status != DocumentJobStatus.PENDING:
            return None

        now = datetime.utcnow()
        job.status = DocumentJobStatus.RUNNING
        job.stage = DocumentJobStage.PREPARING
        job.progress = 5
        job.attempts += 1
        job.started_at = now
        job.lease_until = now + timedelta(seconds=lease_seconds)

        session.add(job)
        await session.commit()
        await session.refresh(job)
        await self._emit_progress(job)
        return job

    async def update_progress(
        self,
        session: AsyncSession,
        job_id: uuid.UUID,
        stage: DocumentJobStage,
        progress: int,
        lease_seconds: int = 120,
    ) -> Optional[DocumentJob]:
        """Update job stage and progress percentage, refreshing the lease."""
        result = await session.execute(
            select(DocumentJob).where(DocumentJob.id == job_id)
        )
        job = result.scalars().first()
        if not job:
            return None

        now = datetime.utcnow()
        job.stage = stage
        job.progress = max(0, min(100, progress))
        job.lease_until = now + timedelta(seconds=lease_seconds)

        session.add(job)
        await session.commit()
        await session.refresh(job)
        await self._emit_progress(job)
        return job

    async def complete_job(
        self,
        session: AsyncSession,
        job_id: uuid.UUID,
        result_summary: Optional[Dict[str, Any]] = None,
    ) -> Optional[DocumentJob]:
        """Mark job as successfully COMPLETED."""
        result = await session.execute(
            select(DocumentJob).where(DocumentJob.id == job_id)
        )
        job = result.scalars().first()
        if not job:
            return None

        now = datetime.utcnow()
        job.status = DocumentJobStatus.COMPLETED
        job.stage = DocumentJobStage.COMPLETED
        job.progress = 100
        job.finished_at = now
        job.lease_until = None
        job.result_summary = result_summary

        session.add(job)
        await session.commit()
        await session.refresh(job)
        await self._emit_progress(job)
        return job

    async def fail_job(
        self,
        session: AsyncSession,
        job_id: uuid.UUID,
        error_message: str,
        can_retry: bool = True,
    ) -> Optional[DocumentJob]:
        """Mark job failed or re-queue if attempts remain."""
        result = await session.execute(
            select(DocumentJob).where(DocumentJob.id == job_id)
        )
        job = result.scalars().first()
        if not job:
            return None

        now = datetime.utcnow()
        job.error = error_message
        job.lease_until = None

        if can_retry and job.attempts < job.max_attempts:
            # Re-queue for next attempt
            job.status = DocumentJobStatus.PENDING
            job.stage = DocumentJobStage.QUEUED
        else:
            job.status = DocumentJobStatus.FAILED
            job.stage = DocumentJobStage.FAILED
            job.finished_at = now

        session.add(job)
        await session.commit()
        await session.refresh(job)
        await self._emit_progress(job)
        return job

    async def submit_job(
        self,
        session: AsyncSession,
        document_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> DocumentJob:
        """Create job record and enqueue to broker."""
        job = await self.create_job(session, document_id, user_id)
        await session.commit()
        await session.refresh(job)
        await self.broker.enqueue(job.id)
        return job

    async def execute_job(self, job_id: uuid.UUID) -> bool:
        """
        Execute document extraction pipeline for a job:
        1. Claim job
        2. Set document status to PROCESSING
        3. Run extraction pipeline
        4. Validate schema and mismatch rules
        5. Update document to EXTRACTION_COMPLETED or FAILED
        6. Complete or fail job
        """
        async with async_session() as session:
            job = await self.claim_job(session, job_id)
            if not job:
                logger.warning(f"Failed to claim job {job_id} (already claimed or missing)")
                return False

            doc_result = await session.execute(
                select(Document).where(Document.id == job.document_id)
            )
            document = doc_result.scalars().first()
            if not document:
                await self.fail_job(session, job_id, "Associated document not found", can_retry=False)
                return False

            # Mark document PROCESSING
            document.status = DocumentStatus.PROCESSING
            session.add(document)
            await session.commit()

        # Step 2: Run pipeline
        try:
            async with async_session() as session:
                await self.update_progress(session, job_id, DocumentJobStage.OCR_PROCESSING, 25)

            if not os.path.exists(document.file_path):
                raise FileNotFoundError(f"File not found on disk: {document.file_path}")

            original_type = document.document_type
            pipe_result = await asyncio.to_thread(
                extraction_pipeline.process_document,
                document.file_path,
                filename=document.original_filename,
                expected_type=original_type or "",
            )

            async with async_session() as session:
                await self.update_progress(session, job_id, DocumentJobStage.EXTRACTING, 75)

                extracted_type = _normalize_extracted_type(
                    pipe_result.get("documentType", "unknown"),
                    original_type or "",
                )
                metadata = pipe_result.get("metadata", {})
                source = metadata.get("source", "none")

                # Mismatch check
                if original_type and extracted_type not in ("unknown", original_type):
                    if not is_compatible_type(extracted_type, original_type):
                        if document.classification_confidence is not None and document.classification_confidence >= 0.8:
                            document.status = DocumentStatus.FAILED
                            document.rejection_reason = pipe_result.get("documentMatchReason") or (
                                f"Uploaded document type '{original_type}' does not match "
                                f"extracted type '{extracted_type}'. Please upload the correct document."
                            )
                            session.add(document)
                            await session.commit()
                            await self.fail_job(session, job_id, document.rejection_reason, can_retry=False)
                            return False

                # Required fields / confidence check
                pipe_fields = pipe_result.get("fields", {})
                pipe_conf = pipe_result.get("confidence", 0)
                has_fields = bool(pipe_fields) and any(
                    v is not None and (not isinstance(v, str) or v.strip())
                    for v in (pipe_fields.values() if isinstance(pipe_fields, dict) else [])
                )
                if (not has_fields and pipe_conf < 30) or (
                    not has_fields and extracted_type != "unknown"
                ):
                    document.status = DocumentStatus.FAILED
                    document.rejection_reason = (
                        "Extraction completed but no fields could be extracted. "
                        "The document may be unreadable, of poor quality, or an unsupported type. "
                        "Please upload a clearer scan or try a different document."
                    )
                    session.add(document)
                    await session.commit()
                    await self.fail_job(session, job_id, document.rejection_reason, can_retry=False)
                    return False

                # Populate document extraction fields
                document.document_type = extracted_type if extracted_type != "unknown" else original_type
                document.ocr_text = pipe_result.get("rawText", "")
                document.ocr_confidence = float(pipe_result.get("confidence", 0.0))
                model_used = metadata.get("model", "")
                document.ocr_engine = _format_engine_name(source, model_used)
                document.extracted_fields = pipe_fields
                document.schema_version = pipe_result.get("schemaVersion", "1.0")

                quality = pipe_result.get("quality", {})
                if quality:
                    document.image_quality_score = quality.get("score")
                    document.quality_issues = quality.get("issues")

                document.status = DocumentStatus.EXTRACTION_COMPLETED
                document.rejection_reason = None
                session.add(document)
                await session.commit()

                # Cross-document validation across student's valid documents
                try:
                    all_valid_stmt = (
                        select(Document)
                        .where(Document.user_id == job.user_id)
                        .where(Document.status.in_([
                            DocumentStatus.EXTRACTION_COMPLETED,
                            DocumentStatus.VERIFIED,
                        ]))
                    )
                    all_valid_res = await session.execute(all_valid_stmt)
                    all_valid_docs = all_valid_res.scalars().all()
                    if all_valid_docs:
                        from app.services.extraction.cross_doc_validator import cross_doc_validator
                        cross_doc_validator.validate_and_autofill(all_valid_docs)
                        for d in all_valid_docs:
                            session.add(d)
                        await session.commit()
                except Exception as cve:
                    logger.warning(f"Cross-document validation skipped for job {job_id}: {cve}")

                summary = {
                    "document_id": str(document.id),
                    "document_type": document.document_type,
                    "confidence": document.ocr_confidence,
                    "ocr_engine": document.ocr_engine,
                    "status": "completed",
                }
                await self.complete_job(session, job_id, result_summary=summary)
                return True

        except Exception as e:
            logger.error(f"Error processing document job {job_id}: {e}", exc_info=True)
            async with async_session() as session:
                doc_res = await session.execute(
                    select(Document).where(Document.id == job.document_id)
                )
                current_doc = doc_res.scalars().first()
                if current_doc:
                    current_doc.status = DocumentStatus.FAILED
                    current_doc.rejection_reason = f"Extraction failed: {str(e)[:200]}"
                    session.add(current_doc)
                    await session.commit()
                await self.fail_job(session, job_id, str(e), can_retry=True)
            return False

    async def _emit_progress(self, job: DocumentJob) -> None:
        """Emit Socket.IO progress event to user room if socket server is initialized."""
        payload = {
            "job_id": str(job.id),
            "document_id": str(job.document_id),
            "user_id": str(job.user_id),
            "status": job.status.value if hasattr(job.status, "value") else str(job.status),
            "stage": job.stage.value if hasattr(job.stage, "value") else str(job.stage),
            "progress": job.progress,
            "attempts": job.attempts,
            "error": job.error,
            "result_summary": job.result_summary,
        }
        if getattr(self, "progress_callback", None):
            try:
                res = self.progress_callback(job, payload)
                if asyncio.iscoroutine(res):
                    await res
            except Exception as cb_err:
                logger.warning(f"progress_callback error: {cb_err}")

        try:
            from app.socket.manager import sio
            await sio.emit("document_job_progress", payload, room=f"user:{job.user_id}")
        except Exception:
            # Socket emit is non-critical during tests or before socket init
            pass

    async def _worker_loop(self) -> None:
        """Background loop that retrieves jobs from the broker and executes them."""
        logger.info("Document job worker loop started")
        while not self._stop_event.is_set():
            try:
                job_id = await self.broker.get_next_job(timeout=1.0)
                if job_id is None:
                    continue
                logger.info(f"Worker picked up job {job_id}")
                await self.execute_job(job_id)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Worker loop unhandled error: {e}", exc_info=True)
                await asyncio.sleep(0.5)
        logger.info("Document job worker loop stopped")

    async def recover_stale_jobs(self, session: AsyncSession) -> int:
        """
        Recover stale/interrupted jobs upon worker boot or periodic check:
        1. Find RUNNING jobs whose lease has expired (or lease_until is null).
           - If attempts < max_attempts: re-queue as PENDING and enqueue to broker.
           - If attempts >= max_attempts: mark as FAILED and fail associated document.
        2. Enqueue any PENDING jobs into broker that were left in the DB.
        Returns count of recovered jobs.
        """
        now = datetime.utcnow()
        recovered_count = 0

        # 1. Stale RUNNING jobs
        stale_stmt = select(DocumentJob).where(
            DocumentJob.status == DocumentJobStatus.RUNNING,
            (DocumentJob.lease_until < now) | (DocumentJob.lease_until.is_(None)),
        )
        stale_result = await session.execute(stale_stmt)
        stale_jobs = stale_result.scalars().all()

        requeued_ids = set()
        for job in stale_jobs:
            recovered_count += 1
            if job.attempts < job.max_attempts:
                logger.info(
                    f"Recovering stale running job {job.id} (attempt {job.attempts}/{job.max_attempts}) -> re-queueing"
                )
                job.status = DocumentJobStatus.PENDING
                job.stage = DocumentJobStage.QUEUED
                job.lease_until = None
                session.add(job)
                await self.broker.enqueue(job.id)
                requeued_ids.add(job.id)
                await self._emit_progress(job)
            else:
                logger.warning(
                    f"Failing stale running job {job.id}: attempts {job.attempts} reached max {job.max_attempts}"
                )
                job.status = DocumentJobStatus.FAILED
                job.stage = DocumentJobStage.FAILED
                job.finished_at = now
                job.lease_until = None
                job.error = "Worker lease expired; maximum retry attempts exceeded"
                session.add(job)

                doc_res = await session.execute(
                    select(Document).where(Document.id == job.document_id)
                )
                doc = doc_res.scalars().first()
                if doc and doc.status not in (DocumentStatus.EXTRACTION_COMPLETED, DocumentStatus.VERIFIED):
                    doc.status = DocumentStatus.FAILED
                    doc.rejection_reason = job.error
                    session.add(doc)

                await self._emit_progress(job)

        # 2. PENDING jobs in DB not yet queued in broker (e.g. from crash right after commit)
        pending_stmt = select(DocumentJob).where(
            DocumentJob.status == DocumentJobStatus.PENDING
        )
        pending_result = await session.execute(pending_stmt)
        pending_jobs = pending_result.scalars().all()
        for p_job in pending_jobs:
            if p_job.id not in requeued_ids:
                await self.broker.enqueue(p_job.id)
                requeued_ids.add(p_job.id)

        await session.commit()
        return recovered_count

    async def start(self) -> None:
        """Start worker background loop, running crash recovery first."""
        if self._worker_task and not self._worker_task.done():
            return
        self._stop_event.clear()

        # Run crash recovery on startup
        try:
            async with async_session() as session:
                recovered = await self.recover_stale_jobs(session)
                if recovered > 0:
                    logger.info(f"Crash recovery restored {recovered} stale job(s)")
        except Exception as e:
            logger.error(f"Error during crash recovery on worker start: {e}", exc_info=True)

        self._worker_task = asyncio.create_task(self._worker_loop())
        logger.info("DocumentJobWorker started")

    async def stop(self) -> None:
        """Gracefully stop worker background loop."""
        self._stop_event.set()
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await asyncio.wait_for(self._worker_task, timeout=3.0)
            except (asyncio.CancelledError, asyncio.TimeoutError):
                pass
            self._worker_task = None
        logger.info("DocumentJobWorker stopped")


document_job_worker = DocumentJobWorker()
