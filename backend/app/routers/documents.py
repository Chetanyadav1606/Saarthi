"""
Documents router — upload, OCR, classification, extraction, checklist, and admin verification.

Key business rules:
- Upload ONLY saves the file and marks status as UPLOADED. No OCR happens.
- OCR only starts when the user explicitly clicks "Start Extraction".
- After extraction, status moves through: PROCESSING → OCR_COMPLETED → EXTRACTION_COMPLETED.
- If extraction fails, status becomes FAILED.
"""

import os
import uuid
import json
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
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
    ChangeDocumentTypeRequest, GenerateProfileResponse, AdmissionProfile,
)
from app.middleware.auth import get_current_user, require_admin
from app.models.user import User, AdmissionStatus
from app.models.document import Document, DocumentStatus
from app.services.ocr_service import ocr_service
from app.services.document_classifier import document_classifier, document_checklist, TYPE_DISPLAY_NAMES
from app.services.image_quality import check_image_quality
from app.services.extraction_pipeline import extraction_pipeline
from app.services.extraction_schemas import is_compatible_type

logger = logging.getLogger(__name__)
settings = get_settings()
router = APIRouter(prefix="/documents", tags=["Documents"])

ALLOWED_TYPES = {
    "application/pdf", "image/jpeg", "image/png", "image/webp", "image/tiff",
}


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
    """
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{file.content_type}' not allowed. Allowed: {', '.join(ALLOWED_TYPES)}",
        )

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Max size: {settings.MAX_UPLOAD_SIZE_MB}MB",
        )

    # Image quality gate — reject unreadable images before saving
    if file.content_type and file.content_type.startswith("image/"):
        try:
            from PIL import Image as PILImage
            import io
            img = PILImage.open(io.BytesIO(content))
            quality = check_image_quality(img)
            if not quality["pass"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"Image quality check failed: {quality['reason']}",
                )
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(f"Image quality check error (continuing): {e}")

    user_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(user_dir, exist_ok=True)

    ext = os.path.splitext(file.filename)[1] if file.filename else ""
    unique_filename = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(user_dir, unique_filename)

    with open(file_path, "wb") as f:
        f.write(content)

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

    parsed_task_id = uuid.UUID(task_id) if task_id else None
    document = Document(
        user_id=current_user.id,
        task_id=parsed_task_id,
        filename=unique_filename,
        original_filename=file.filename or "unknown",
        file_path=file_path,
        file_type=file.content_type or "application/octet-stream",
        file_size_bytes=len(content),
        status=DocumentStatus.UPLOADED,
        document_type=classified_type,
        document_type_display=display_name,
        classification_confidence=class_confidence,
        # NO OCR fields set — they remain None
    )
    session.add(document)
    await session.flush()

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
    """
    Start extraction on documents. Runs the full pipeline (VLM → fallback → validation).

    If document_ids provided: processes those docs regardless of status (supports retry).
    If not: processes all UPLOADED and FAILED docs for the user.
    """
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

    result = await session.execute(statement)
    documents = result.scalars().all()

    if not documents:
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

    results = []
    successful = 0
    failed = 0

    for document in documents:
        # Mark as processing
        document.status = DocumentStatus.PROCESSING
        session.add(document)
        await session.flush()

        try:
            if not os.path.exists(document.file_path):
                raise FileNotFoundError(f"File not found on disk: {document.file_path}")

            # Run extraction pipeline (VLM primary, PaddleOCR+LLM fallback)
            pipe_result = extraction_pipeline.process_document(
                document.file_path, filename=document.original_filename
            )

            extracted_type = pipe_result.get("documentType", "unknown")
            metadata = pipe_result.get("metadata", {})
            source = metadata.get("source", "none")

            # Document type mismatch check: if user explicitly set a type at upload
            # and the extracted type is incompatible, reject the document
            original_type = document.document_type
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

            # Store extraction results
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
            document.ocr_engine = source

            # Set final status
            document.status = DocumentStatus.EXTRACTION_COMPLETED
            session.add(document)
            await session.flush()

            successful += 1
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
                f"Extraction completed: doc={document.id}, type={document.document_type}, "
                f"confidence={document.classification_confidence}"
            )

        except Exception as e:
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

            logger.error(f"Extraction failed for doc={document.id}: {e}")

    return StartExtractionResponse(
        results=results,
        total_processed=len(documents),
        successful=successful,
        failed=failed,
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
    if current_user.role == "student" and document.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    # Update type
    document.document_type = body.document_type
    document.document_type_display = TYPE_DISPLAY_NAMES.get(body.document_type, body.document_type)
    document.classification_confidence = 1.0  # User manually set

    # Re-extract fields if OCR text exists
    if document.ocr_text:
        from app.services.document_extractor import document_extractor
        extracted = document_extractor.extract(body.document_type, document.ocr_text)
        document.extracted_fields = {
            "schemaVersion": document.schema_version or "1.0",
            "fields": extracted,
            "documentMatch": True,
            "confidence": 85,
        }
        document.status = DocumentStatus.EXTRACTION_COMPLETED

    session.add(document)
    await session.flush()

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
            return sn.get("firstName") or sn.get("surname") or str(sn.get("middleName", ""))
        if isinstance(sn, str):
            return sn or None

    if field_key == "address":
        addr = fields.get("address")
        if isinstance(addr, dict):
            if "value" in addr:
                return addr["value"]
            parts = [v for v in [addr.get("street"), addr.get("locality"), addr.get("villageOrCity"), addr.get("district")] if v]
            return ", ".join(parts) if parts else None
        if isinstance(addr, str):
            return addr or None

    if field_key == "name":
        for nested_key in ["name", "studentName", "candidateName"]:
            v = fields.get(nested_key)
            if isinstance(v, dict):
                if "value" in v:
                    return v["value"]
                return v.get("firstName") or v.get("surname") or str(v.get("middleName", ""))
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
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List all documents uploaded by the current user."""
    statement = (
        select(Document)
        .where(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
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
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """List all documents awaiting admin verification (admin only)."""
    statement = (
        select(Document)
        .where(Document.status == DocumentStatus.UPLOADED)
        .order_by(Document.created_at.asc())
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
    """Verify or reject a document (admin only)."""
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
    return DocumentRead.model_validate(document)


@router.get("/diag-engines")
async def diag_engines(
    current_user: User = Depends(get_current_user),
):
    """Diagnostic endpoint — test each engine independently. Returns timing for each step."""
    import time, io, base64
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
        from app.services.ocr_service import ocr_service as _ocr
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
    if current_user.role == "student" and document.user_id != current_user.id:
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
    if current_user.role == "student" and document.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    if not os.path.exists(document.file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")
    return FileResponse(
        path=document.file_path,
        media_type=document.file_type,
        filename=document.original_filename,
    )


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
    if current_user.role == "student" and document.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Delete file from disk if exists
    if os.path.exists(document.file_path):
        try:
            os.remove(document.file_path)
        except Exception as e:
            logger.error(f"Failed to delete file {document.file_path}: {e}")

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
    statement = select(Document).where(Document.id == doc_id)
    result = await session.execute(statement)
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if current_user.role == "student" and document.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    if not os.path.exists(document.file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")

    document.status = DocumentStatus.PROCESSING
    session.add(document)
    await session.flush()

    try:
        pipe_result = extraction_pipeline.process_document(
            document.file_path, filename=document.original_filename
        )

        extracted_type = pipe_result.get("documentType", "unknown")
        metadata = pipe_result.get("metadata", {})
        source = metadata.get("source", "none")

        # Document type mismatch check
        original_type = document.document_type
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
        document.ocr_engine = source
        document.status = DocumentStatus.EXTRACTION_COMPLETED
        session.add(document)
        await session.flush()

        return ProcessOCRResponse(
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
    except Exception as e:
        document.status = DocumentStatus.FAILED
        session.add(document)
        await session.flush()
        raise HTTPException(status_code=500, detail=f"OCR processing failed: {str(e)}")
