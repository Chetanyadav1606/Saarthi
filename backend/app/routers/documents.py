"""
Documents router — upload, OCR, classification, extraction, checklist, and admin verification.

Key business rules:
- Upload ONLY saves the file and marks status as UPLOADED. No OCR happens.
- OCR only starts when the user explicitly clicks "Start Extraction".
- After extraction, status moves through: PROCESSING → EXTRACTION_COMPLETED.
- If extraction fails, status becomes FAILED.
"""

import os
import uuid
import asyncio
import logging
import hashlib
from typing import List, Optional, Dict, Any
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.database import get_session
from app.config import get_settings
from app.schemas.document import (
    DocumentRead, DocumentVerify, DocumentChecklistItem,
    DocumentChecklistResponse, ProcessOCRResponse,
    StartExtractionRequest, StartExtractionResponse, ExtractionResultItem,
    ChangeDocumentTypeRequest, UpdateDocumentFieldsRequest,
    GenerateProfileResponse, AdmissionProfile,
)
from app.middleware.auth import get_current_user, require_admin
from app.models.user import User, AdmissionStatus
from app.models.document import Document, DocumentStatus
from app.services.auth.authorization_service import authorization_service
from app.services.extraction.document_classifier import document_classifier, document_checklist, TYPE_DISPLAY_NAMES
from app.services.ocr.image_quality import check_image_quality
from app.services.extraction.extraction_pipeline import extraction_pipeline
from app.services.extraction.extraction_schemas import is_compatible_type
from app.services.core.audit_service import audit_service

logger = logging.getLogger(__name__)


# Maps classifier output types to canonical document_type values
# that match REQUIRED_DOCS keys on the frontend.
_TYPE_NORMALIZE = {
    "ssc": "ssc_marksheet",
    "hsc": "hsc_marksheet",
    "lc": None,  # resolved below — prefers original_type
    "leaving_certificate": None,
    "aadhaar": "aadhaar",
}


def _normalize_extracted_type(extracted_type: str, original_type: str = "") -> str:
    """Map short classifier types to canonical frontend-friendly document types."""
    canonical = _TYPE_NORMALIZE.get(extracted_type)
    if canonical is not None:
        return canonical
    if extracted_type in ("lc", "leaving_certificate"):
        if original_type in ("ssc_leaving_certificate", "hsc_leaving_certificate"):
            return original_type
        if original_type and original_type in ("ssc_marksheet", "hsc_marksheet"):
            # LC uploaded to a marksheet slot — rare, keep original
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

settings = get_settings()
router = APIRouter(prefix="/documents", tags=["Documents"])

ALLOWED_TYPES = {
    "application/pdf",
    "image/jpeg", "image/png", "image/webp", "image/tiff",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _check_image_file_quality(file_path: str) -> Dict[str, Any]:
    """Inspect image quality in a worker thread without blocking the event loop."""
    from PIL import Image as PILImage
    with PILImage.open(file_path) as img:
        return check_image_quality(img)


@router.post("/upload", response_model=DocumentRead, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    task_id: str = Form(default=None),
    document_type: str = Form(default=None),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a document. ONLY saves the file — does NOT run OCR.
    Classifies by filename/user-provided type only.
    Streams upload in chunks to prevent memory spikes.
    """
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{file.content_type}' not allowed. Allowed: {', '.join(ALLOWED_TYPES)}",
        )

    user_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(user_dir, exist_ok=True)

    ext = os.path.splitext(file.filename)[1] if file.filename else ""
    unique_filename = f"{uuid.uuid4().hex}{ext}"
    temp_filename = f".upload_{uuid.uuid4().hex}.tmp"
    temp_path = os.path.join(user_dir, temp_filename)
    final_path = os.path.join(user_dir, unique_filename)

    chunk_size = 64 * 1024  # 64 KB streaming chunks
    hasher = hashlib.sha256()
    total_size = 0
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    try:
        with open(temp_path, "wb") as f:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                total_size += len(chunk)
                if total_size > max_bytes:
                    raise HTTPException(
                        status_code=400,
                        detail=f"File too large. Max size: {settings.MAX_UPLOAD_SIZE_MB}MB",
                    )
                hasher.update(chunk)
                f.write(chunk)
    except Exception:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass
        raise

    # Image quality gate — run off main thread to prevent event loop blocking
    if file.content_type and file.content_type.startswith("image/"):
        try:
            quality = await asyncio.to_thread(_check_image_file_quality, temp_path)
            if not quality.get("pass", True):
                if os.path.exists(temp_path):
                    try:
                        os.remove(temp_path)
                    except Exception:
                        pass
                raise HTTPException(
                    status_code=400,
                    detail=f"Image quality check failed: {quality.get('reason', 'Image quality check failed')}",
                )
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(f"Image quality check error (continuing): {e}")

    file_hash = hasher.hexdigest()

    # Cross-User Duplicate Check
    dup_result = await session.execute(
        select(Document).where(Document.file_hash == file_hash)
    )
    if dup_result.scalars().first():
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass
        raise HTTPException(
            status_code=409,
            detail="Duplicate document detected. This exact file has already been uploaded."
        )

    # Move temp file to final location
    os.replace(temp_path, final_path)

    # Classify by filename only — NO OCR
    classified_type = document_type  # User-provided type takes priority
    display_name = None
    class_confidence = None

    if not classified_type:
        # Try to classify by filename
        fname_type, fname_conf = document_classifier.classify_by_filename(file.filename or "")
        if fname_type:
            classified_type = fname_type
            class_confidence = fname_conf
            display_name = TYPE_DISPLAY_NAMES.get(fname_type, fname_type)
    else:
        display_name = TYPE_DISPLAY_NAMES.get(classified_type, classified_type)
        class_confidence = 1.0  # User explicitly set the type

    # Update user's admission status if not already set
    if current_user.admission_status == AdmissionStatus.NOT_APPLIED:
        current_user.admission_status = AdmissionStatus.APPLIED

    # Delete old document of the same type before creating a new one
    if classified_type:
        old_result = await session.execute(
            select(Document)
            .where(Document.user_id == current_user.id)
            .where(Document.document_type == classified_type)
        )
        for old_doc in old_result.scalars().all():
            # Delete file from disk
            if old_doc.file_path and os.path.exists(old_doc.file_path):
                try:
                    os.remove(old_doc.file_path)
                except Exception as e:
                    logger.warning(f"Failed to delete old file {old_doc.file_path}: {e}")
            await session.delete(old_doc)
            logger.info(
                "Replaced old document id=%s type=%s with new upload",
                old_doc.id, classified_type,
            )

    parsed_task_id = uuid.UUID(task_id) if task_id else None
    document = Document(
        user_id=current_user.id,
        task_id=parsed_task_id,
        filename=unique_filename,
        original_filename=file.filename or "unknown",
        file_path=final_path,
        file_type=file.content_type or "application/octet-stream",
        file_size_bytes=total_size,
        file_hash=file_hash,
        status=DocumentStatus.UPLOADED,
        document_type=classified_type,
        document_type_display=display_name,
        classification_confidence=class_confidence,
        # NO OCR fields set — they remain None
    )
    session.add(document)
    await session.commit()
    await session.refresh(document)

    logger.info(
        f"Document uploaded (no OCR): user={current_user.id}, type={classified_type}, "
        f"filename={file.filename}"
    )

    return DocumentRead.model_validate(document)


@router.post("/start-extraction", response_model=StartExtractionResponse)
async def start_extraction(
    body: StartExtractionRequest = None,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _stage = "entry"
    _sid = str(getattr(current_user, 'id', '?'))
    logger.info("[START_EX] stage=%s user=%s", _stage, _sid)

    try:
        _stage = "request_validated"
        logger.info("[START_EX] stage=%s body=%s doc_ids=%s", _stage, type(body).__name__,
                     body.document_ids if body and body.document_ids else "none")

        _stage = "build_query"
        # Get documents to process
        if body and body.document_ids:
            statement = (
                select(Document)
                .where(Document.user_id == current_user.id)
                .where(Document.id.in_(body.document_ids))
            )
        else:
            # Process all UPLOADED or FAILED documents (supports retry)
            statement = (
                select(Document)
                .where(Document.user_id == current_user.id)
                .where(Document.status.in_([
                    DocumentStatus.UPLOADED,
                    DocumentStatus.FAILED,
                ]))
            )
        _stage = "exec_query"
        result = await session.execute(statement)
        documents = result.scalars().all()
        logger.info("[START_EX] stage=%s found=%d", _stage, len(documents))

        _stage = "check_documents"
        if not documents:
            logger.info("[START_EX] stage=%s no_docs_found", _stage)
            all_result = await session.execute(
                select(Document).where(Document.user_id == current_user.id)
            )
            all_docs = all_result.scalars().all()
            statuses = {}
            for d in all_docs:
                s = d.status.value if hasattr(d.status, 'value') else str(d.status)
                statuses[s] = statuses.get(s, 0) + 1
            status_summary = ", ".join(f"{k}={v}" for k, v in statuses.items()) if statuses else "no documents"
            if body and body.document_ids:
                detail = f"Specified documents not found or not accessible. Current user has: {status_summary}"
            else:
                detail = f"No UPLOADED or FAILED documents found (current: {status_summary}). Use document_ids to retry already-processed documents, or upload new ones."
            raise HTTPException(status_code=404, detail=detail)

        _stage = "enter_loop"
        logger.info("[START_EX] stage=%s doc_count=%d", _stage, len(documents))
        results = []
        successful = 0
        failed = 0

        for idx, document in enumerate(documents):
            _stage = f"loop_start_doc{idx}"
            logger.info("[START_EX] stage=%s doc_id=%s idx=%d/%d", _stage, document.id, idx+1, len(documents))

            # Mark as processing
            document.status = DocumentStatus.PROCESSING
            session.add(document)
            await session.flush()

            _stage = f"loop_pipeline_doc{idx}"
            try:
                if not os.path.exists(document.file_path):
                    raise FileNotFoundError(f"File not found on disk: {document.file_path}")

                logger.info("[START_EX] stage=%s doc_id=%s file_path=%s", _stage, document.id, document.file_path)
                original_type = document.document_type
                pipe_result = await asyncio.to_thread(
                    extraction_pipeline.process_document,
                    document.file_path, filename=document.original_filename,
                    expected_type=original_type or "",
                )
                _stage = f"loop_pipeline_done_doc{idx}"
                logger.info("[START_EX] stage=%s doc_id=%s doc_type=%s", _stage, document.id, pipe_result.get("documentType"))

                _stage = f"loop_assign_doc{idx}"
                extracted_type = _normalize_extracted_type(
                    pipe_result.get("documentType", "unknown"),
                    original_type or "",
                )
                metadata = pipe_result.get("metadata", {})
                source = metadata.get("source", "none")
                if original_type and extracted_type not in ("unknown", original_type):
                    if not is_compatible_type(extracted_type, original_type):
                        # Only flag mismatch if the uploaded type was explicitly set
                        if document.classification_confidence is not None and document.classification_confidence >= 0.8:
                            document.status = DocumentStatus.FAILED
                            document.rejection_reason = pipe_result.get("documentMatchReason") or (
                                f"Uploaded document type '{original_type}' does not match "
                                f"extracted type '{extracted_type}'. Please upload the correct document."
                            )
                            session.add(document)
                            await session.flush()
                            failed += 1
                            results.append(ExtractionResultItem(
                                document_id=document.id,
                                document_type=original_type,
                                document_type_display=document.document_type_display,
                                status="failed",
                                error=document.rejection_reason,
                            ))
                            continue

                # Check if extraction produced any useful data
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
                    await session.flush()
                    failed += 1
                    results.append(ExtractionResultItem(
                        document_id=document.id,
                        document_type=document.document_type or extracted_type,
                        document_type_display=document.document_type_display,
                        status="failed",
                        error=document.rejection_reason,
                    ))
                    continue

                # Store extraction results
                if extracted_type == "unknown" and original_type:
                    document.document_type = original_type
                    document.document_type_display = TYPE_DISPLAY_NAMES.get(
                        original_type, original_type
                    )
                else:
                    document.document_type = extracted_type
                    document.document_type_display = TYPE_DISPLAY_NAMES.get(
                        extracted_type, extracted_type
                    )
                document.classification_confidence = pipe_result.get("confidence", 0) / 100.0
                document.schema_version = pipe_result.get("schemaVersion", "1.0")
                document.ocr_text = metadata.get("rawText", "")[:10000]
                document.extracted_fields = {
                    "schemaVersion": pipe_result.get("schemaVersion", "1.0"),
                    "fields": pipe_result.get("fields", {}),
                    "documentMatch": pipe_result.get("documentMatch", False),
                    "confidence": pipe_result.get("confidence", 0),
                }
                model_name = metadata.get("extractorModel", "")
                document.ocr_engine = _format_engine_name(source, model_name)

                # Extraction never verifies a document. Only the admin verify
                # endpoint may set VERIFIED (two-step verification, A-18).
                document.status = DocumentStatus.EXTRACTION_COMPLETED

                session.add(document)
                await session.flush()
                await session.commit()

                successful += 1
                _stage = f"loop_build_result_doc{idx}"
                results.append(ExtractionResultItem(
                    document_id=document.id,
                    document_type=document.document_type,
                    document_type_display=document.document_type_display,
                    classification_confidence=document.classification_confidence,
                    ocr_confidence=0.0,
                    ocr_engine=document.ocr_engine,
                    extracted_fields=document.extracted_fields,
                    status="extraction_completed",
                ))

                logger.info(
                    "[START_EX] completed: doc=%s, type=%s, conf=%s",
                    document.id, document.document_type, document.classification_confidence
                )

            except Exception as e:
                _stage = f"loop_exception_doc{idx}"
                logger.error("[START_EX] FAILED at stage=%s doc_id=%s error=%s", _stage, document.id, e)
                logger.exception("[START_EX] full traceback for %s", _stage)
                document.status = DocumentStatus.FAILED
                document.rejection_reason = str(e)[:500]
                session.add(document)
                await session.flush()

                failed += 1
                results.append(ExtractionResultItem(
                    document_id=document.id,
                    document_type=document.document_type,
                    document_type_display=document.document_type_display,
                    status="failed",
                    error=str(e),
                ))

        # Cross-document validation/auto-fill step
        _stage = "cross_document_validation"
        try:
            # Query all EXTRACTION_COMPLETED or VERIFIED documents of the user
            all_valid_stmt = (
                select(Document)
                .where(Document.user_id == current_user.id)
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
                await session.flush()
        except Exception as cve:
            logger.error("[START_EX] Cross-document validation failed: %s", cve, exc_info=True)

        _stage = "build_response"
        logger.info("[START_EX] stage=%s successful=%d failed=%d total=%d", _stage, successful, failed, len(documents))
        response = StartExtractionResponse(
            results=results,
            total_processed=len(documents),
            successful=successful,
            failed=failed,
        )
        _stage = "commit_transaction"
        await session.commit()
        _stage = "return_response"
        logger.info("[START_EX] stage=%s", _stage)
        return response

    except HTTPException:
        raise
    except Exception as e:
        _stage_detail = _stage
        logger.error("[START_EX] UNHANDLED EXCEPTION at stage=%s user=%s error=%s", _stage_detail, _sid, e)
        logger.exception("[START_EX] UNHANDLED traceback at stage=%s", _stage_detail)
        from starlette.responses import JSONResponse
        return JSONResponse(
            status_code=500,
            content={"detail": f"start_extraction failed at stage=[{_stage_detail}]: {str(e)}"},
        )


@router.patch("/{doc_id}/change-type", response_model=DocumentRead)
async def change_document_type(
    doc_id: uuid.UUID,
    body: ChangeDocumentTypeRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Manually change a document's type.
    Used when auto-classification confidence is < 80%.
    Re-runs extraction with the new type.
    """
    statement = select(Document).where(Document.id == doc_id)
    result = await session.execute(statement)
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if not authorization_service.can_access_document(current_user, document):
        raise HTTPException(status_code=403, detail="Access denied")

    # Update type
    document.document_type = body.document_type
    document.document_type_display = TYPE_DISPLAY_NAMES.get(body.document_type, body.document_type)
    document.classification_confidence = 1.0  # User manually set

    # Re-extract fields if OCR text exists
    if document.ocr_text:
        from app.services.extraction.document_extractor import document_extractor
        extracted = document_extractor.extract(body.document_type, document.ocr_text)
        # Convert {value, confidence} wrappers to raw values to match pipeline format
        raw_fields = {}
        for k, v in extracted.items():
            if isinstance(v, dict) and "value" in v:
                raw_fields[k] = v["value"]
            else:
                raw_fields[k] = v
        document.extracted_fields = {
            "schemaVersion": document.schema_version or "1.0",
            "fields": raw_fields,
            "documentMatch": True,
            "confidence": 85,
        }
        document.status = DocumentStatus.EXTRACTION_COMPLETED

    session.add(document)
    await session.flush()

    return DocumentRead.model_validate(document)


@router.patch("/{doc_id}/fields", response_model=DocumentRead)
async def update_document_fields(
    doc_id: uuid.UUID,
    body: UpdateDocumentFieldsRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Update a document's extracted fields (Step 2 manual editing)."""
    statement = select(Document).where(Document.id == doc_id)
    result = await session.execute(statement)
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if not authorization_service.can_access_document(current_user, document):
        raise HTTPException(status_code=403, detail="Access denied")

    existing = document.extracted_fields or {}
    existing["fields"] = body.fields
    document.extracted_fields = existing
    session.add(document)
    await session.commit()
    await session.refresh(document)
    return DocumentRead.model_validate(document)


def _get_profile_value(fields: Dict[str, Any], field_key: str) -> Optional[str]:
    """Extract a string value from nested fields by key name.

    Tries:
    1. Direct key lookup (percentage, result)
    2. Nested lookup for simple objects (studentName.firstName)
    3. Dict-to-string for complex objects (address → "street, city, pincode")
    """
    if not fields or not isinstance(fields, dict):
        return None

    # Direct lookup
    val = fields.get(field_key)
    if isinstance(val, dict) and "value" in val:
        val = val["value"]
    if val is not None and not isinstance(val, (dict, list)):
        s = str(val).strip()
        return s if s else None

    # Try nested: match field_key to a parent key, take first child
    if field_key == "studentName":
        sn = fields.get("studentName")
        if isinstance(sn, dict):
            if "value" in sn:
                return sn["value"]
            parts = [sn.get("firstName"), sn.get("middleName"), sn.get("surname")]
            parts = [p for p in parts if p]
            return " ".join(parts) if parts else None
        if isinstance(sn, str):
            return sn or None

    if field_key == "address":
        addr = fields.get("address")
        if isinstance(addr, dict):
            if "value" in addr:
                return addr["value"]
            if addr.get("raw"):
                return addr["raw"]
            parts = [v for v in [
                addr.get("houseNumber"), addr.get("street"), addr.get("locality"),
                addr.get("villageOrCity"), addr.get("district"),
                addr.get("state"), addr.get("pincode"),
            ] if v]
            return ", ".join(parts) if parts else None
        if isinstance(addr, str):
            return addr or None

    if field_key == "name":
        for nested_key in ["name", "studentName", "candidateName"]:
            v = fields.get(nested_key)
            if isinstance(v, dict):
                if "value" in v:
                    return v["value"]
                parts = [v.get("firstName"), v.get("middleName"), v.get("surname")]
                parts = [p for p in parts if p]
                return " ".join(parts) if parts else None
            if isinstance(v, str) and v.strip():
                return v.strip()

    return None


# ──────────────────────────────────────────────
# Profile Generation (used by frontend)
# ──────────────────────────────────────────────


@router.post("/generate-profile", response_model=GenerateProfileResponse)
async def generate_admission_profile(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Generate a consolidated admission profile JSON from all extracted documents.
    Maps each document type to the required output structure.
    """
    statement = (
        select(Document)
        .where(Document.user_id == current_user.id)
        .where(Document.status.in_([
            DocumentStatus.EXTRACTION_COMPLETED,
            DocumentStatus.VERIFIED,
        ]))
    )
    result = await session.execute(statement)
    docs = result.scalars().all()

    profile = {
        "aadhaar_card": {"name": "", "gender": "", "address": "", "dateOfBirth": "", "aadhaarNumber": ""},
        "school_leaving_certificate": {"motherName": "", "caste": "", "lastSchoolAttended": "", "studentName": "", "dateOfLeaving": ""},
        "college_leaving_certificate": {"lastSchoolAttended": "", "studentName": "", "board": "", "dateOfLeaving": ""},
        "ssc_result": {"percentage": "", "totalMarks": "", "examYear": "", "candidateName": "", "seatNumber": "", "result": ""},
        "hsc_result": {"percentage": "", "totalMarks": "", "examYear": "", "candidateName": "", "stream": "", "result": ""},
    }

    missing_fields = []
    total_fields = 0
    filled_fields = 0

    # Map document types to profile keys
    type_mapping = {
        "aadhaar": "aadhaar_card",
        "ssc_leaving_certificate": "school_leaving_certificate",
        "hsc_leaving_certificate": "college_leaving_certificate",
        "ssc_marksheet": "ssc_result",
        "ssc_passing": "ssc_result",
        "hsc_marksheet": "hsc_result",
        "hsc_passing": "hsc_result",
        "lc": "school_leaving_certificate",
        "ssc_lc": "school_leaving_certificate",
        "hsc_lc": "college_leaving_certificate",
        "leaving_certificate": "school_leaving_certificate",
    }

    for doc in docs:
        if not doc.document_type or not doc.extracted_fields:
            continue

        profile_key = type_mapping.get(doc.document_type)
        if not profile_key:
            continue

        # New nested format: extracted_fields = {"schemaVersion": ..., "fields": {nested}}
        stored = doc.extracted_fields
        fields = stored.get("fields", {}) if isinstance(stored, dict) and "fields" in stored else stored

        for field_key in profile[profile_key]:
            total_fields += 1
            val = _get_profile_value(fields, field_key)
            if val:
                profile[profile_key][field_key] = val
                filled_fields += 1
            else:
                missing_fields.append(f"{profile_key}.{field_key}")

    # Count fields that weren't covered by any document
    for section_key, section_fields in profile.items():
        for field_key, field_val in section_fields.items():
            if f"{section_key}.{field_key}" not in missing_fields and not field_val:
                missing_fields.append(f"{section_key}.{field_key}")
                total_fields += 1

    completeness = (filled_fields / total_fields * 100) if total_fields > 0 else 0.0

    return GenerateProfileResponse(
        profile=AdmissionProfile(**profile),
        completeness=round(completeness, 1),
        missing_fields=missing_fields,
    )


@router.get("/my-documents", response_model=List[DocumentRead])
async def list_my_documents(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List documents uploaded by the current user with pagination."""
    statement = (
        select(Document)
        .where(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await session.execute(statement)
    docs = result.scalars().all()
    return [DocumentRead.model_validate(d) for d in docs]


@router.get("/checklist", response_model=DocumentChecklistResponse)
async def get_document_checklist(
    category: str = Query("general", description="Admission category: general, obc, sc_st, ews, lateral, nri"),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get the document checklist for the current user, showing which are uploaded and which are missing."""
    statement = (
        select(Document)
        .where(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
    )
    result = await session.execute(statement)
    docs = result.scalars().all()

    uploaded_types = []
    for doc in docs:
        if doc.document_type:
            uploaded_types.append(doc.document_type)

    checklist = document_checklist.compute_checklist(uploaded_types, category)

    # Merge verification status
    doc_map = {}
    for doc in docs:
        if doc.document_type:
            key = doc.document_type
            if key not in doc_map or doc.created_at > doc_map[key]["created_at"]:
                doc_map[key] = {
                    "status": doc.status.value,
                    "created_at": doc.created_at,
                }

    items = []
    for c in checklist:
        item_type = c["type"]
        if item_type in doc_map:
            doc_status = doc_map[item_type]["status"]
            if doc_status == "verified":
                c["status"] = "verified"
            elif doc_status == "processing":
                c["status"] = "pending_verification"
            elif doc_status == "rejected":
                c["status"] = "rejected"
            elif doc_status == "extraction_completed":
                c["status"] = "uploaded"
            elif doc_status == "ocr_completed":
                c["status"] = "uploaded"
            elif doc_status == "failed":
                c["status"] = "failed"
            else:
                c["status"] = "uploaded"
        items.append(DocumentChecklistItem(**c))

    uploaded_count = sum(1 for item in items if item.status in ("uploaded", "verified", "pending_verification"))
    total = len(items)
    completion_pct = int(round(100 * uploaded_count / total)) if total > 0 else 0

    return DocumentChecklistResponse(
        required_documents=items,
        completion_percentage=completion_pct,
        uploaded_count=uploaded_count,
        total_required=total,
    )


@router.get("/pending", response_model=List[DocumentRead])
async def list_pending_documents(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """List extracted documents awaiting admin verification with pagination (admin only)."""
    statement = (
        select(Document)
        .where(Document.status == DocumentStatus.EXTRACTION_COMPLETED)
        .order_by(Document.created_at.asc())
        .offset(offset)
        .limit(limit)
    )
    result = await session.execute(statement)
    docs = result.scalars().all()
    return [DocumentRead.model_validate(d) for d in docs]


@router.patch("/{doc_id}/verify", response_model=DocumentRead)
async def verify_document(
    doc_id: uuid.UUID,
    verification: DocumentVerify,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """Verify or reject a document (admin only; the only path that sets VERIFIED)."""
    statement = select(Document).where(Document.id == doc_id)
    result = await session.execute(statement)
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if verification.status not in (DocumentStatus.VERIFIED, DocumentStatus.REJECTED):
        raise HTTPException(status_code=400, detail="Status must be 'verified' or 'rejected'")

    document.status = verification.status
    document.verified_by = admin.id
    document.verified_at = datetime.utcnow()
    if verification.status == DocumentStatus.REJECTED:
        document.rejection_reason = verification.rejection_reason

    session.add(document)
    await session.flush()

    status_label = "verified" if verification.status == DocumentStatus.VERIFIED else "rejected"

    from app.services.core.audit_service import audit_service
    await audit_service.log(
        session, action=f"document.{status_label}", resource="documents",
        user_id=admin.id, user_email=admin.email,
        resource_id=str(document.id),
        details={"owner_id": str(document.user_id), "filename": document.original_filename},
    )

    # Notify the document owner (persist → commit → emit).
    from app.services.notification.notification_service import notification_service
    from app.socket.manager import emit_notification, _serialize_notification

    rejection_note = (
        f" Reason: {document.rejection_reason}" if verification.status == DocumentStatus.REJECTED and document.rejection_reason else ""
    )
    notice = await notification_service.create(
        session,
        recipient_id=document.user_id,
        sender_id=admin.id,
        n_type="system_alert",
        title=f"Document {status_label}",
        body=f"Your document '{document.original_filename}' was {status_label} by the admissions team.{rejection_note}",
        payload={"route": "/documents"},
    )

    await session.commit()
    from app.services.core.cache_service import cache_service
    await cache_service.delete("admin:dashboard")
    await emit_notification(str(notice.recipient_id), _serialize_notification(notice))

    return DocumentRead.model_validate(document)


@router.get("/diag-engines")
async def diag_engines(
    current_user: User = Depends(get_current_user),
):
    """Diagnostic endpoint — test each engine independently. Returns timing for each step."""
    import time
    import io
    import base64
    from PIL import Image as PILImage

    results = {}
    errors = {}

    # 1. Check Ollama is reachable
    try:
        t0 = time.time()
        import httpx
        r = httpx.get(f"{settings.OLLAMA_BASE_URL}/api/tags", timeout=5.0)
        results["ollama_reachable"] = f"OK ({time.time()-t0:.1f}s)"
        models = r.json().get("models", [])
        results["ollama_models"] = [m["name"] for m in models]
    except Exception as e:
        results["ollama_reachable"] = "FAIL"
        errors["ollama_reachable"] = str(e)

    # 2. Check VLM with a tiny test
    try:
        t0 = time.time()
        tiny_img = PILImage.new("RGB", (100, 100), color="white")
        buffered = io.BytesIO()
        tiny_img.save(buffered, format="PNG")
        img_b64 = base64.b64encode(buffered.getvalue()).decode()
        import httpx
        r = httpx.post(
            f"{settings.OLLAMA_BASE_URL}/api/chat",
            json={
                "model": settings.OLLAMA_VISION_MODEL,
                "messages": [{"role": "user", "content": "Say OK", "images": [img_b64]}],
                "stream": False,
                "options": {"temperature": 0.0, "num_predict": 10},
            },
            timeout=15.0,
        )
        results["vlm_test"] = f"OK ({time.time()-t0:.1f}s)"
    except Exception as e:
        results["vlm_test"] = "FAIL"
        errors["vlm_test"] = str(e)

    # 3. Check PaddleOCR is initialized
    try:
        t0 = time.time()
        from app.services.ocr.ocr_service import ocr_service as _ocr
        results["paddleocr_init"] = str(_ocr._ocr is not None)
        if _ocr._ocr is not None:
            import numpy as np
            import cv2
            tiny_img2 = PILImage.new("RGB", (100, 100), color="white")
            tiny_cv = cv2.cvtColor(np.array(tiny_img2), cv2.COLOR_RGB2BGR)
            _ocr._ocr.ocr(tiny_cv, cls=True)
            results["paddleocr_ocr"] = f"OK ({time.time()-t0:.1f}s)"
        else:
            results["paddleocr_ocr"] = "SKIPPED (not initialized)"
    except Exception as e:
        results["paddleocr_ocr"] = "FAIL"
        errors["paddleocr_ocr"] = str(e)

    return {"results": results, "errors": errors, "config": {
        "OLLAMA_BASE_URL": settings.OLLAMA_BASE_URL,
        "OLLAMA_VISION_MODEL": settings.OLLAMA_VISION_MODEL,
        "OLLAMA_MODEL": settings.OLLAMA_MODEL,
    }}


@router.get("/{doc_id}", response_model=DocumentRead)
async def get_document(
    doc_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get a specific document's details."""
    statement = select(Document).where(Document.id == doc_id)
    result = await session.execute(statement)
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if not authorization_service.can_access_document(current_user, document):
        raise HTTPException(status_code=403, detail="Access denied")
    return DocumentRead.model_validate(document)


@router.get("/{doc_id}/file")
async def serve_document_file(
    doc_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Serve the actual document file for preview/download."""
    statement = select(Document).where(Document.id == doc_id)
    result = await session.execute(statement)
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if not authorization_service.can_access_document(current_user, document):
        raise HTTPException(status_code=403, detail="Access denied")
    if not os.path.exists(document.file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")
    return FileResponse(
        path=document.file_path,
        media_type=document.file_type,
        filename=document.original_filename,
    )


@router.delete("/clear")
async def clear_my_documents(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Delete all documents (files + DB records) for the current user."""
    statement = select(Document).where(Document.user_id == current_user.id)
    result = await session.execute(statement)
    documents = result.scalars().all()

    deleted = 0
    for doc in documents:
        if doc.file_path and os.path.exists(doc.file_path):
            try:
                os.remove(doc.file_path)
            except Exception as e:
                logger.warning(f"Failed to delete file {doc.file_path}: {e}")
        await session.delete(doc)
        deleted += 1

    if deleted > 0:
        await audit_service.log(
            session,
            action="document.cleared",
            resource="documents",
            user_id=current_user.id,
            user_email=current_user.email,
            details={"deleted_count": deleted},
        )

    await session.commit()
    return {"detail": f"Deleted {deleted} document(s)", "deleted": deleted}

@router.delete("/{doc_id}")
async def delete_document(
    doc_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Delete a specific document."""
    statement = select(Document).where(Document.id == doc_id)
    result = await session.execute(statement)
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if not authorization_service.can_access_document(current_user, document):
        raise HTTPException(status_code=403, detail="Access denied")

    # Delete file from disk if exists
    if os.path.exists(document.file_path):
        try:
            os.remove(document.file_path)
        except Exception as e:
            logger.error(f"Failed to delete file {document.file_path}: {e}")

    await audit_service.log(
        session,
        action="document.deleted",
        resource="document",
        user_id=current_user.id,
        user_email=current_user.email,
        resource_id=str(doc_id),
        details={"document_type": document.document_type},
    )
    await session.delete(document)
    await session.commit()
    return {"detail": "Document deleted successfully"}

@router.post("/{doc_id}/process-ocr", response_model=ProcessOCRResponse)
async def process_document_ocr(
    doc_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Trigger AI OCR + classification + extraction on a single document."""
    _stage = "request_received"
    logger.info("[OCR_FLOW] stage=%s doc_id=%s user=%s", _stage, doc_id, current_user.id)

    try:
        statement = select(Document).where(Document.id == doc_id)
        result = await session.execute(statement)
        document = result.scalar_one_or_none()
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        if not authorization_service.can_access_document(current_user, document):
            raise HTTPException(status_code=403, detail="Access denied")
        if not os.path.exists(document.file_path):
            raise HTTPException(status_code=404, detail="File not found on disk")

        _stage = "mark_processing"
        document.status = DocumentStatus.PROCESSING
        session.add(document)
        await session.flush()
        logger.info("[OCR_FLOW] stage=%s doc_id=%s", _stage, doc_id)

        _stage = "pipeline_start"
        logger.info("[OCR_FLOW] stage=%s doc_id=%s file_path=%s", _stage, doc_id, document.file_path)
        original_type = document.document_type
        pipe_result = await asyncio.to_thread(
            extraction_pipeline.process_document,
            document.file_path, filename=document.original_filename,
            expected_type=original_type or "",
        )
        _stage = "pipeline_end"
        logger.info("[OCR_FLOW] stage=%s doc_id=%s doc_type=%s", _stage, doc_id, pipe_result.get("documentType"))

        extracted_type = _normalize_extracted_type(
            pipe_result.get("documentType", "unknown"),
            original_type or "",
        )
        metadata = pipe_result.get("metadata", {})
        source = metadata.get("source", "none")
        if original_type and extracted_type not in ("unknown", original_type):
            if not is_compatible_type(extracted_type, original_type):
                if document.classification_confidence is not None and document.classification_confidence >= 0.8:
                    document.status = DocumentStatus.FAILED
                    document.rejection_reason = pipe_result.get("documentMatchReason") or (
                        f"Uploaded document type '{original_type}' does not match "
                        f"extracted type '{extracted_type}'. Please upload the correct document."
                    )
                    session.add(document)
                    await session.flush()
                    raise HTTPException(
                        status_code=400,
                        detail=document.rejection_reason,
                    )

        _stage = "check_empty_fields"
        pipe_fields = pipe_result.get("fields", {})
        pipe_conf = pipe_result.get("confidence", 0)
        has_fields = bool(pipe_fields) and any(
            v is not None and (not isinstance(v, str) or v.strip())
            for v in (pipe_fields.values() if isinstance(pipe_fields, dict) else [])
        )
        if not has_fields and pipe_conf < 30:
            document.status = DocumentStatus.FAILED
            document.rejection_reason = (
                "Extraction completed but no fields could be extracted. "
                "The document may be unreadable, of poor quality, or an unsupported type. "
                "Please upload a clearer scan or try a different document."
            )
            session.add(document)
            await session.flush()
            raise HTTPException(status_code=400, detail=document.rejection_reason)

        _stage = "assign_fields"
        if extracted_type == "unknown" and original_type:
            document.document_type = original_type
            document.document_type_display = TYPE_DISPLAY_NAMES.get(
                original_type, original_type
            )
        else:
            document.document_type = extracted_type
            document.document_type_display = TYPE_DISPLAY_NAMES.get(
                extracted_type, extracted_type
            )
        document.classification_confidence = pipe_result.get("confidence", 0) / 100.0
        document.schema_version = pipe_result.get("schemaVersion", "1.0")
        document.ocr_text = metadata.get("rawText", "")[:10000]
        document.extracted_fields = {
            "schemaVersion": pipe_result.get("schemaVersion", "1.0"),
            "fields": pipe_result.get("fields", {}),
            "documentMatch": pipe_result.get("documentMatch", False),
            "confidence": pipe_result.get("confidence", 0),
        }
        model_name = metadata.get("extractorModel", "")
        document.ocr_engine = _format_engine_name(source, model_name)
        document.status = DocumentStatus.EXTRACTION_COMPLETED
        session.add(document)
        await session.flush()
        await session.commit()
        _stage = "fields_assigned"
        logger.info("[OCR_FLOW] stage=%s doc_id=%s", _stage, doc_id)

        _stage = "construct_response"
        response = ProcessOCRResponse(
            document_id=document.id,
            document_type=document.document_type,
            document_type_display=document.document_type_display,
            classification_confidence=document.classification_confidence,
            ocr_confidence=0.0,
            ocr_engine=document.ocr_engine,
            extracted_fields=document.extracted_fields,
            text_preview=document.ocr_text[:500] if document.ocr_text else None,
            recommendation="EXTRACTED",
        )
        _stage = "response_serialization"
        logger.info("[OCR_FLOW] stage=%s doc_id=%s response_class=%s", _stage, doc_id, type(response).__name__)
        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error("[OCR_FLOW] FAILED at stage=%s doc_id=%s error=%s", _stage, doc_id, e)
        logger.exception("[OCR_FLOW] full traceback for stage=%s", _stage)
        document.status = DocumentStatus.FAILED
        session.add(document)
        await session.flush()
        raise HTTPException(status_code=500, detail=f"OCR processing failed at stage=[{_stage}]: {str(e)}")
