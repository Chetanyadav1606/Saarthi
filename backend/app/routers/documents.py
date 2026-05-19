"""
Documents router — upload, OCR, classification, extraction, checklist, and admin verification.
"""

import os
import uuid
import json
import logging
from typing import List, Optional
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
)
from app.middleware.auth import get_current_user, require_admin
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.services.ocr_service import ocr_service
from app.services.document_classifier import document_classifier, document_checklist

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
    """Upload a document. Auto-classifies and runs OCR."""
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

    user_dir = os.path.join(settings.UPLOAD_DIR, str(current_user.id))
    os.makedirs(user_dir, exist_ok=True)

    ext = os.path.splitext(file.filename)[1] if file.filename else ""
    unique_filename = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(user_dir, unique_filename)

    with open(file_path, "wb") as f:
        f.write(content)

    # Run OCR + classification
    ocr_result = ocr_service.process_document(file_path, filename=file.filename or "")

    extracted_fields = ocr_result.get("extracted_fields") or {}
    classified_type = ocr_result.get("document_type") or (document_type[:64] if document_type else None)

    # Update user's admission status if not already set
    if current_user.admission_status == "not_applied":
        current_user.admission_status = "applied"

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
        document_type_display=ocr_result.get("document_type_display"),
        classification_confidence=ocr_result.get("classification_confidence"),
        ocr_text=ocr_result.get("full_text", "")[:10000],
        ocr_confidence=ocr_result.get("average_confidence"),
        extracted_fields=extracted_fields if extracted_fields else None,
    )
    session.add(document)
    await session.flush()

    # Store extracted fields as JSON for easy retrieval
    logger.info(
        f"Document uploaded: user={current_user.id}, type={classified_type}, "
        f"confidence={ocr_result.get('classification_confidence')}, "
        f"fields={list(extracted_fields.keys()) if extracted_fields else 'none'}"
    )

    return DocumentRead.model_validate(document)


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
    admin: Optional[User] = Depends(require_admin),
):
    """Trigger AI OCR + classification + extraction on a document."""
    statement = select(Document).where(Document.id == doc_id)
    result = await session.execute(statement)
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if not os.path.exists(document.file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")

    document.status = DocumentStatus.PROCESSING
    session.add(document)
    await session.flush()

    try:
        ocr_result = ocr_service.process_document(
            document.file_path, filename=document.original_filename
        )
        document.ocr_text = ocr_result.get("full_text", "")[:10000]
        document.ocr_confidence = ocr_result.get("average_confidence", 0.0)
        document.document_type = ocr_result.get("document_type", document.document_type)
        document.document_type_display = ocr_result.get("document_type_display")
        document.classification_confidence = ocr_result.get("classification_confidence")
        document.extracted_fields = ocr_result.get("extracted_fields") or {}
        document.status = DocumentStatus.UPLOADED
        session.add(document)
        await session.flush()

        return ProcessOCRResponse(
            document_id=document.id,
            document_type=document.document_type,
            document_type_display=document.document_type_display,
            classification_confidence=document.classification_confidence,
            ocr_confidence=document.ocr_confidence,
            extracted_fields=document.extracted_fields,
            text_preview=document.ocr_text[:500] if document.ocr_text else None,
            recommendation=ocr_result.get("recommendation"),
        )
    except Exception as e:
        document.status = DocumentStatus.UPLOADED
        session.add(document)
        await session.flush()
        raise HTTPException(status_code=500, detail=f"OCR processing failed: {str(e)}")
