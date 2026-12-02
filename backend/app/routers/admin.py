"""
Admin router — dashboard, system stats, user management, and application review.
All endpoints require admin privileges.
"""

import csv
import io
import os
import uuid
import re
from typing import Optional, Dict, Any, List
from pydantic import BaseModel
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Body
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import case, true
from sqlmodel import select, func, or_


from app.database import get_session
from app.schemas.user import UserRead, UserUpdate
from app.middleware.auth import require_admin
from app.models.user import User, UserRole, AdmissionStatus, stage_from_admission_status
from app.models.document import Document, DocumentStatus
from app.models.task import UserTask, OnboardingTask, TaskStatus
from app.models.ticket import SupportTicket, TicketStatus
from app.models.conversation import Conversation
from app.models.knowledge import KnowledgeEntry
from app.models.admission_application import AdmissionApplication
from app.config import get_settings
from app.schemas.document import DocumentRead, StudentDocumentSummary
from app.services.admission.enrollment_rules import document_gate
from app.services.core.audit_service import audit_service

from app.services.core.cache_service import cache_service

router = APIRouter(prefix="/admin", tags=["Admin"])
settings = get_settings()


@router.get("/dashboard")
async def admin_dashboard(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Get aggregated dashboard statistics for the admin panel in a single query."""
    # Caching: TTL 30s with explicit invalidation on mutations (P2.6). Max stale window: 30s.
    async def _compute_dashboard():
        u = select(
            func.count(User.id).label("total_users"),
            func.count(case((User.role == UserRole.STUDENT, 1))).label("student_count"),
            func.count(case((User.role == UserRole.ADMIN, 1))).label("admin_count"),
            func.count(case((User.role == UserRole.MENTOR, 1))).label("mentor_count"),
            func.count(case((User.admission_status.in_([
                AdmissionStatus.APPLIED.value,
                AdmissionStatus.DOCUMENTS_UPLOADED.value,
                AdmissionStatus.DOCUMENTS_VERIFIED.value,
            ]), 1))).label("applied_count"),
            func.count(case((User.admission_status.in_([
                AdmissionStatus.DOCUMENTS_UPLOADED.value,
                AdmissionStatus.DOCUMENTS_VERIFIED.value,
            ]), 1))).label("docs_uploaded_count"),
            func.count(case((User.admission_status == AdmissionStatus.DOCUMENTS_VERIFIED.value, 1))).label("verified_count"),
            func.count(case((User.admission_status == AdmissionStatus.APPROVED.value, 1))).label("approved_count"),
            func.count(case((User.admission_status == AdmissionStatus.ENROLLED.value, 1))).label("enrolled_count"),
        ).subquery("u")

        d = select(
            func.count(Document.id).label("total_docs"),
            func.count(case((Document.status == "uploaded", 1))).label("pending_docs"),
        ).subquery("d")

        t = select(
            func.count(UserTask.id).label("total_tasks"),
            func.count(case((UserTask.status == TaskStatus.COMPLETED, 1))).label("completed_tasks"),
        ).subquery("t")

        k = select(
            func.count(case((SupportTicket.status == TicketStatus.OPEN, 1))).label("open_tickets"),
        ).subquery("k")

        c = select(
            func.count(Conversation.id).label("total_convs"),
        ).subquery("c")

        b = select(
            func.count(KnowledgeEntry.id).label("total_kb"),
        ).subquery("b")

        stmt = select(
            u.c.total_users,
            u.c.student_count,
            u.c.admin_count,
            u.c.mentor_count,
            u.c.applied_count,
            u.c.docs_uploaded_count,
            u.c.verified_count,
            u.c.approved_count,
            u.c.enrolled_count,
            d.c.total_docs,
            d.c.pending_docs,
            t.c.total_tasks,
            t.c.completed_tasks,
            k.c.open_tickets,
            c.c.total_convs,
            b.c.total_kb,
        ).select_from(u).join(d, true()).join(t, true()).join(k, true()).join(c, true()).join(b, true())

        row = (await session.execute(stmt)).one()
        total_tasks = row.total_tasks or 0
        completed_tasks = row.completed_tasks or 0

        return {
            "users": {
                "total": row.total_users or 0,
                "students": row.student_count or 0,
                "admins": row.admin_count or 0,
                "mentors": row.mentor_count or 0,
            },
            "admissions": {
                "applied": row.applied_count or 0,
                "documents_uploaded": row.docs_uploaded_count or 0,
                "verified": row.verified_count or 0,
                "approved": row.approved_count or 0,
                "enrolled": row.enrolled_count or 0,
            },
            "documents": {
                "total": row.total_docs or 0,
                "pending_verification": row.pending_docs or 0,
            },
            "tasks": {
                "total": total_tasks,
                "completed": completed_tasks,
                "completion_rate": round(completed_tasks / total_tasks * 100, 1)
                if total_tasks > 0
                else 0,
            },
            "tickets": {
                "open": row.open_tickets or 0,
            },
            "conversations": {
                "total": row.total_convs or 0,
            },
            "knowledge_base": {
                "total_entries": row.total_kb or 0,
            },
        }

    return await cache_service.get_or_set("admin:dashboard", _compute_dashboard, ttl=30)


@router.get("/dashboard/refresh")
async def admin_dashboard_refresh(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Refresh admin dashboard statistics on demand by invalidating cached dashboard."""
    await cache_service.delete("admin:dashboard")
    return await admin_dashboard(session=session, _admin=_admin)


@router.get("/export")
async def export_data(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Export all student admission data as CSV."""
    stmt = select(User).where(User.role == UserRole.STUDENT)
    result = await session.execute(stmt)
    students = result.scalars().all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Full Name", "Email", "Phone", "Admission Status", "Stage", "Created At"])
    
    for s in students:
        writer.writerow([
            str(s.id), 
            s.full_name, 
            s.email, 
            s.phone, 
            s.admission_status,
            s.stage,
            s.created_at.isoformat() if s.created_at else ""
        ])
    
    output.seek(0)
    await audit_service.log(
        session,
        action="export.generated",
        resource="student_data",
        user_id=_admin.id,
        user_email=_admin.email,
        details={"format": "csv", "count": len(students)},
    )
    await session.commit()

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=saarthi_students_export.csv"}
    )


# ─── APPLICATION REVIEW SYSTEM ─────────────────────────────────────────

@router.get("/applications")
async def list_applications(
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """List all student applications with optional filters in a single query."""
    doc_count_subq = (
        select(func.count(Document.id))
        .where(Document.user_id == User.id)
        .correlate(User)
        .scalar_subquery()
        .label("document_count")
    )
    statement = (
        select(
            User,
            AdmissionApplication.program_choice,
            AdmissionApplication.pipeline_percent,
            doc_count_subq,
        )
        .outerjoin(AdmissionApplication, AdmissionApplication.user_id == User.id)
        .where(User.role == UserRole.STUDENT)
        .order_by(User.created_at.desc())
    )
    if status:
        statement = statement.where(User.admission_status == status)
    if search:
        statement = statement.where(
            or_(
                User.full_name.ilike(f"%{search}%"),
                User.email.ilike(f"%{search}%")
            )
        )
    result = await session.execute(statement.offset(skip).limit(limit))
    rows = result.all()

    applications = []
    for student, program_choice, pipeline_percent, doc_count in rows:
        applications.append({
            "id": str(student.id),
            "full_name": student.full_name,
            "email": student.email,
            "phone": student.phone,
            "role": student.role,
            "admission_status": student.admission_status,
            "screening_status": student.screening_status,  # coordinator recommendation (W7-02)
            "stage": student.stage,
            "created_at": student.created_at.isoformat() if student.created_at else None,
            "program_choice": program_choice,
            "pipeline_percent": pipeline_percent if pipeline_percent is not None else 0,
            "document_count": doc_count or 0,
            "mentor_id": str(student.mentor_id) if student.mentor_id else None,
        })

    return applications


@router.get("/applications/{user_id}")
async def get_application_detail(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Get full application detail for admin review including documents and AI verification."""
    student = await session.get(User, user_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    # Get admission application
    app_stmt = select(AdmissionApplication).where(
        AdmissionApplication.user_id == user_id
    )
    app_result = await session.execute(app_stmt)
    application = app_result.scalar_one_or_none()

    # Get documents
    doc_stmt = (
        select(Document)
        .where(Document.user_id == user_id)
        .order_by(Document.created_at.desc())
    )
    doc_result = await session.execute(doc_stmt)
    documents = doc_result.scalars().all()

    # Get tasks
    task_stmt = (
        select(UserTask, OnboardingTask)
        .join(OnboardingTask, UserTask.task_id == OnboardingTask.id, isouter=True)
        .where(UserTask.user_id == user_id)
        .order_by(UserTask.created_at.desc())
    )
    task_result = await session.execute(task_stmt)
    tasks = task_result.all()

    # Build AI verification summary
    ai_verification = _build_ai_verification(application, documents)

    return {
        "student": {
            "id": str(student.id),
            "full_name": student.full_name,
            "email": student.email,
            "phone": student.phone,
            "avatar_url": student.avatar_url,
            "role": student.role,
            "admission_status": student.admission_status,
            "screening_status": student.screening_status,  # coordinator recommendation (W7-02)
            "screened_at": student.screened_at.isoformat() if student.screened_at else None,
            "stage": student.stage,
            "mentor_id": str(student.mentor_id) if student.mentor_id else None,
            "created_at": student.created_at.isoformat() if student.created_at else None,
        },
        "application": {
            "full_name": application.full_name if application else None,
            "email": application.email if application else None,
            "phone": application.phone if application else None,
            "date_of_birth": str(application.date_of_birth) if application and application.date_of_birth else None,
            "program_choice": application.program_choice if application else None,
            "previous_institution": application.previous_institution if application else None,
            "board_10": application.board_10 if application else None,
            "percentage_10": application.percentage_10 if application else None,
            "board_12": application.board_12 if application else None,
            "percentage_12": application.percentage_12 if application else None,
            "address_line1": application.address_line1 if application else None,
            "city": application.city if application else None,
            "state": application.state if application else None,
            "postal_code": application.postal_code if application else None,
            "country": application.country if application else None,
            "guardian_name": application.guardian_name if application else None,
            "guardian_phone": application.guardian_phone if application else None,
            "pipeline_percent": application.pipeline_percent if application else 0,
            "updated_at": application.updated_at.isoformat() if application and application.updated_at else None,
        } if application else None,
        "documents": [
            {
                "id": str(doc.id),
                "original_filename": doc.original_filename,
                "file_type": doc.file_type,
                "file_size_bytes": doc.file_size_bytes,
                "document_type": doc.document_type,
                "status": doc.status,
                "ocr_text": doc.ocr_text,
                "ocr_confidence": doc.ocr_confidence,
                "rejection_reason": doc.rejection_reason,
                "verification_errors": doc.verification_errors,
                "verified_by": str(doc.verified_by) if doc.verified_by else None,
                "verified_at": doc.verified_at.isoformat() if doc.verified_at else None,
                "created_at": doc.created_at.isoformat() if doc.created_at else None,
            }
            for doc in documents
        ],
        "tasks": [
            {
                "id": str(ut.id),
                "title": ot.title if ot else "Task",
                "status": ut.status,
                "due_date": ot.deadline.isoformat() if ot and ot.deadline else None,
            }
            for ut, ot in tasks
        ],
        "ai_verification": ai_verification,
    }


@router.post("/applications/{user_id}/approve")
async def approve_application(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """Approve a student's admission application."""
    student = await session.get(User, user_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    # Precondition 1: Application row must exist
    app_record = (
        await session.execute(
            select(AdmissionApplication).where(AdmissionApplication.user_id == user_id)
        )
    ).scalars().first()
    if not app_record:
        raise HTTPException(
            status_code=409,
            detail="Cannot approve: No admission application found for student",
        )

    # Precondition 2: State machine check (cannot approve if ENROLLED, already APPROVED, or NOT_APPLIED)
    if student.admission_status == AdmissionStatus.ENROLLED:
        raise HTTPException(status_code=409, detail="Cannot approve: Student is already ENROLLED")
    if student.admission_status == AdmissionStatus.APPROVED:
        raise HTTPException(status_code=409, detail="Application is already approved")
    if student.admission_status == AdmissionStatus.NOT_APPLIED:
        raise HTTPException(status_code=409, detail="Cannot approve: Student has not applied")
    if student.admission_status == AdmissionStatus.REJECTED:
        raise HTTPException(status_code=409, detail="Cannot approve a rejected application")

    # Precondition 3: documents exist and every uploaded document is VERIFIED.
    # The same gate guards enrollment (payment_service._can_enroll), W7-02.
    gate = await document_gate(session, user_id)
    if not gate.ok:
        raise HTTPException(status_code=409, detail=f"Cannot approve: {gate.reason}")

    previous_status = student.admission_status
    student.admission_status = AdmissionStatus.APPROVED
    student.stage = stage_from_admission_status(AdmissionStatus.APPROVED)
    student.updated_at = datetime.utcnow()
    session.add(student)
    
    from app.services.notification.notification_service import notification_service
    from app.socket.manager import emit_notification, _serialize_notification
    
    notice = await notification_service.create(
        session,
        recipient_id=student.id,
        sender_id=admin.id,
        n_type="system_alert",
        title="Application Approved",
        body="Your admission application has been approved by the admissions team.",
        payload={"route": "/dashboard"},
    )
    await audit_service.log(
        session,
        action="application.approved",
        resource="application",
        user_id=admin.id,
        user_email=admin.email,
        resource_id=str(user_id),
        details={
            "student_id": str(user_id),
            "previous_status": str(previous_status.value if hasattr(previous_status, "value") else previous_status),
            "new_status": AdmissionStatus.APPROVED.value,
            "stage": student.stage.value if hasattr(student.stage, "value") else str(student.stage),
        },
    )
    await session.commit()
    await cache_service.delete("admin:dashboard")
    await emit_notification(str(notice.recipient_id), _serialize_notification(notice))
    
    return {"message": "Application approved", "student_id": str(user_id)}


@router.post("/applications/{user_id}/reject")
async def reject_application(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """Reject a student's admission application."""
    student = await session.get(User, user_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    # Precondition 1: Application row must exist
    app_record = (
        await session.execute(
            select(AdmissionApplication).where(AdmissionApplication.user_id == user_id)
        )
    ).scalars().first()
    if not app_record:
        raise HTTPException(
            status_code=409,
            detail="Cannot reject: No admission application found for student",
        )

    # Precondition 2: State machine check
    if student.admission_status == AdmissionStatus.ENROLLED:
        raise HTTPException(status_code=409, detail="Cannot reject: Student is already ENROLLED")
    if student.admission_status == AdmissionStatus.REJECTED:
        raise HTTPException(status_code=409, detail="Application is already rejected")

    previous_status = student.admission_status
    student.admission_status = AdmissionStatus.REJECTED
    student.stage = stage_from_admission_status(AdmissionStatus.REJECTED)
    student.updated_at = datetime.utcnow()
    session.add(student)
    
    from app.services.notification.notification_service import notification_service
    from app.socket.manager import emit_notification, _serialize_notification
    
    notice = await notification_service.create(
        session,
        recipient_id=student.id,
        sender_id=admin.id,
        n_type="system_alert",
        title="Application Rejected",
        body="Your admission application has been rejected by the admissions team.",
        payload={"route": "/dashboard"},
    )
    await audit_service.log(
        session,
        action="application.rejected",
        resource="application",
        user_id=admin.id,
        user_email=admin.email,
        resource_id=str(user_id),
        details={
            "student_id": str(user_id),
            "previous_status": str(previous_status.value if hasattr(previous_status, "value") else previous_status),
            "new_status": AdmissionStatus.REJECTED.value,
            "stage": student.stage.value if hasattr(student.stage, "value") else str(student.stage),
        },
    )
    await session.commit()
    await cache_service.delete("admin:dashboard")
    await emit_notification(str(notice.recipient_id), _serialize_notification(notice))
    
    return {"message": "Application rejected", "student_id": str(user_id)}


class RequestReuploadPayload(BaseModel):
    document_ids: Optional[List[uuid.UUID]] = None
    reason: Optional[str] = None
    errors: Optional[Dict[str, Any]] = None


@router.post("/applications/{user_id}/request-reupload")
async def request_reupload(
    user_id: uuid.UUID,
    payload: Optional[RequestReuploadPayload] = None,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """Request a student to re-upload specific documents."""
    student = await session.get(User, user_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    if student.admission_status == AdmissionStatus.ENROLLED:
        raise HTTPException(
            status_code=409,
            detail="Cannot request re-upload: Student is already ENROLLED",
        )

    reason = (
        (payload.reason if payload and payload.reason else "Document re-upload requested by admissions team")
        .strip()
    )
    structured_errors = payload.errors if payload and payload.errors else {}

    target_docs: list[Document] = []
    if payload and payload.document_ids:
        for did in payload.document_ids:
            doc = await session.get(Document, did)
            if not doc:
                raise HTTPException(status_code=404, detail=f"Document {did} not found")
            if doc.user_id != user_id:
                raise HTTPException(
                    status_code=400,
                    detail=f"Document {did} does not belong to student {user_id}",
                )
            target_docs.append(doc)
    else:
        # Default: target unverified documents (status != VERIFIED)
        all_docs = (
            await session.execute(
                select(Document).where(Document.user_id == user_id)
            )
        ).scalars().all()
        target_docs = [d for d in all_docs if d.status != DocumentStatus.VERIFIED]
        if not target_docs and all_docs:
            target_docs = all_docs

    for doc in target_docs:
        doc.status = DocumentStatus.REJECTED
        doc.rejection_reason = reason
        doc.verification_errors = {
            "reason": reason,
            "errors": structured_errors,
            "requested_by": str(admin.id),
            "requested_at": datetime.utcnow().isoformat(),
        }
        session.add(doc)

    # No whole-account reset: keep DOCUMENTS_UPLOADED and stage DOCUMENTS
    if student.admission_status != AdmissionStatus.DOCUMENTS_UPLOADED:
        student.admission_status = AdmissionStatus.DOCUMENTS_UPLOADED
        student.stage = stage_from_admission_status(AdmissionStatus.DOCUMENTS_UPLOADED)
        student.updated_at = datetime.utcnow()
        session.add(student)

    from app.services.notification.notification_service import notification_service
    from app.socket.manager import emit_notification, _serialize_notification

    doc_names = [d.document_type or d.original_filename for d in target_docs]
    doc_str = f": {', '.join(doc_names)}" if doc_names else ""
    notice = await notification_service.create(
        session,
        recipient_id=student.id,
        sender_id=admin.id,
        n_type="system_alert",
        title="Document Re-upload Requested",
        body=f"Please re-upload your document(s){doc_str}. Reason: {reason}",
        payload={
            "route": "/documents",
            "targeted_document_ids": [str(d.id) for d in target_docs],
        },
    )
    await audit_service.log(
        session,
        action="application.reupload_requested",
        resource="application",
        user_id=admin.id,
        user_email=admin.email,
        resource_id=str(user_id),
        details={
            "student_id": str(user_id),
            "document_ids": [str(d.id) for d in target_docs],
            "reason": reason,
        },
    )
    await session.commit()
    await emit_notification(str(notice.recipient_id), _serialize_notification(notice))

    return {
        "message": "Re-upload requested",
        "student_id": str(user_id),
        "targeted_document_ids": [str(d.id) for d in target_docs],
    }


@router.post("/applications/{user_id}/resolve-discrepancy")
async def resolve_discrepancy(
    user_id: uuid.UUID,
    payload: Dict[str, Any] = Body(...),
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """
    Resolve a detected discrepancy on student's application.
    Supports actions: 'accept_document', 'keep_student', or 'override'.
    """
    field = payload.get("field")
    action = payload.get("action")
    override_val = payload.get("override_value")
    doc_val = payload.get("document_value")

    if not field:
        raise HTTPException(status_code=400, detail="Field name is required")

    app_stmt = select(AdmissionApplication).where(AdmissionApplication.user_id == user_id)
    res = await session.execute(app_stmt)
    application = res.scalar_one_or_none()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    if action == "accept_document" and doc_val is not None:
        setattr(application, field, str(doc_val).strip())
    elif action == "override" and override_val is not None:
        setattr(application, field, str(override_val).strip())

    application.updated_at = datetime.utcnow()
    session.add(application)
    await audit_service.log(
        session,
        action="application.discrepancy_resolved",
        resource="application",
        user_id=admin.id,
        user_email=admin.email,
        resource_id=str(user_id),
        details={
            "field": field,
            "resolution_action": action,
            "override_value": str(override_val) if override_val is not None else None,
            "document_value": str(doc_val) if doc_val is not None else None,
        },
    )
    await session.commit()
    return {
        "success": True,
        "message": f"Field '{field}' resolved successfully via '{action}'",
        "field": field,
        "action": action,
    }



def _build_ai_verification(application, documents):
    """Build AI verification summary comparing application data with documents."""
    if not application:
        return {
            "overall_confidence": 0,
            "recommendation": "NO_APPLICATION",
            "checks": [],
            "missing_documents": ["Application not submitted"],
        }

    checks = []
    total_confidence = 0
    check_count = 0

    # Check application completeness
    fields = [
        ("full_name", "Full Name"),
        ("email", "Email"),
        ("phone", "Phone"),
        ("date_of_birth", "Date of Birth"),
        ("program_choice", "Program Choice"),
        ("board_10", "10th Board"),
        ("percentage_10", "10th Percentage"),
        ("board_12", "12th Board"),
        ("percentage_12", "12th Percentage"),
        ("guardian_name", "Guardian Name"),
    ]

    filled = 0
    for key, label in fields:
        val = getattr(application, key, None)
        is_filled = bool(val and str(val).strip())
        if is_filled:
            filled += 1
        checks.append({
            "field": label,
            "status": "verified" if is_filled else "missing",
            "confidence": 1.0 if is_filled else 0.0,
            "submitted_value": str(val) if is_filled else None,
            "extracted_value": None,
        })

    completeness = filled / len(fields) if fields else 0

    # Check documents
    doc_types_needed = [
        "ssc_marksheet", "hsc_marksheet", "aadhaar", "photograph",
        "mht_cet_scorecard", "domicile"
    ]
    doc_types_uploaded = {d.document_type for d in documents if d.document_type}
    missing_docs = [dt for dt in doc_types_needed if dt not in doc_types_uploaded]

    # OCR cross-verification for uploaded documents
    for doc in documents:
        if doc.ocr_confidence is not None:
            total_confidence += doc.ocr_confidence
            check_count += 1

    avg_doc_confidence = (total_confidence / check_count) if check_count > 0 else 0
    overall = (completeness * 0.6 + avg_doc_confidence * 0.4) * 100

    if overall >= 85:
        recommendation = "APPROVE"
    elif overall >= 60:
        recommendation = "REVIEW_MANUALLY"
    else:
        recommendation = "REJECT"

    return {
        "overall_confidence": round(overall, 1),
        "recommendation": recommendation,
        "completeness_score": round(completeness * 100, 1),
        "document_confidence": round(avg_doc_confidence * 100, 1),
        "checks": checks,
        "missing_documents": missing_docs,
        "documents_uploaded": len(documents),
        "documents_verified": sum(1 for d in documents if d.status == DocumentStatus.VERIFIED),
    }


# ─── EXISTING USER MANAGEMENT ─────────────────────────────────────────

@router.get("/users", response_model=list[UserRead])
async def admin_list_users(
    role: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """List all users with pagination and optional role filter."""
    statement = select(User)
    if role:
        statement = statement.where(User.role == role)
    statement = statement.order_by(User.created_at.desc()).offset(skip).limit(limit)
    result = await session.execute(statement)
    return [UserRead.model_validate(u) for u in result.scalars().all()]


@router.get("/users/{user_id}", response_model=UserRead)
async def admin_get_user(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Get any user by ID (admin only)."""
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserRead.model_validate(user)


@router.patch("/users/{user_id}", response_model=UserRead)
async def admin_update_user(
    user_id: uuid.UUID,
    update: UserUpdate,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Update profile and admission fields for any user (admin only).

    Role changes are not accepted here; they go through the system-admin role
    service.
    """
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    update_data = update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(user, key, value)
    user.updated_at = datetime.utcnow()
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return UserRead.model_validate(user)


@router.post("/users/{user_id}/assign-mentor")
async def admin_assign_mentor(
    user_id: uuid.UUID,
    mentor_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """Assign a faculty mentor to a student. Notifies both mentor and student."""
    student = await session.get(User, user_id)
    if not student or student.role != UserRole.STUDENT:
        raise HTTPException(status_code=404, detail="Student not found")

    mentor = await session.get(User, mentor_id)
    if not mentor or mentor.role != UserRole.MENTOR:
        raise HTTPException(status_code=400, detail="Invalid mentor")

    changed = student.mentor_id != mentor_id
    if changed:
        student.mentor_id = mentor_id
        student.updated_at = datetime.utcnow()
        session.add(student)

        from app.services.notification.notification_service import notification_service
        from app.socket.manager import emit_notification, _serialize_notification

        notices = await notification_service.create_assignment_notifications(
            session,
            mentor=mentor,
            student=student,
            sender_id=admin.id,
        )
        await session.commit()
        await session.refresh(student)

        for notice in notices:
            await emit_notification(str(notice.recipient_id), _serialize_notification(notice))

        await audit_service.log(
            session,
            action="mentor.assigned",
            resource="user",
            user_id=admin.id,
            user_email=admin.email,
            resource_id=str(user_id),
            details={"student_id": str(user_id), "mentor_id": str(mentor_id)},
        )
        await session.commit()
    else:
        await session.commit()

    return {
        "message": "Mentor assigned successfully",
        "student": UserRead.model_validate(student),
        "mentor_id": str(mentor_id),
        "notified": [str(n.recipient_id) for n in notices] if changed else [],
    }


@router.get("/users/{user_id}/documents", response_model=list[DocumentRead])
async def admin_list_user_documents(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """List documents uploaded by a specific student or user."""
    statement = select(Document).where(Document.user_id == user_id).order_by(Document.created_at.desc())
    result = await session.execute(statement)
    documents = result.scalars().all()
    return [DocumentRead.model_validate(doc) for doc in documents]


@router.get("/documents/{doc_id}/file")
async def admin_view_document_file(
    doc_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Serve a student's uploaded document file directly for admin review."""
    statement = select(Document).where(Document.id == doc_id)
    result = await session.execute(statement)
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if not os.path.exists(document.file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")

    return FileResponse(
        path=document.file_path,
        media_type=document.file_type,
        filename=document.original_filename,
    )


@router.get("/mentors", response_model=list[UserRead])
async def admin_list_mentors(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """List users with mentor role with pagination."""
    stmt = (
        select(User)
        .where(User.role == UserRole.MENTOR)
        .order_by(User.full_name)
        .offset(offset)
        .limit(limit)
    )
    result = await session.execute(stmt)
    mentors = result.scalars().all()

    count_stmt = select(User.mentor_id, func.count(User.id)).where(User.mentor_id.isnot(None)).group_by(User.mentor_id)
    count_res = await session.execute(count_stmt)
    counts = dict(count_res.all())

    mentors_out = []
    for m in mentors:
        m_model = UserRead.model_validate(m)
        m_model.student_count = counts.get(m.id, 0)
        mentors_out.append(m_model)

    return mentors_out


@router.post("/tickets/auto-allot")
async def admin_auto_allot_tickets(
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """Auto-assign all unassigned open tickets to mentors using load balancing.

    Each unassigned ticket (oldest first) is assigned to the mentor with the lowest
    current open-ticket count (tie-broken by mentor ID). Runs in a single transaction
    and notifies every mentor who receives at least one ticket.
    """
    from app.services.ticket_allocation import balance_assignments

    active_statuses = [
        TicketStatus.OPEN,
        TicketStatus.ASSIGNED,
        TicketStatus.IN_PROGRESS,
    ]

    mentors_stmt = (
        select(User)
        .where(User.role == UserRole.MENTOR)
        .order_by(User.id)
    )
    mentors = (await session.execute(mentors_stmt)).scalars().all()

    unassigned_stmt = (
        select(SupportTicket)
        .where(
            SupportTicket.assigned_to.is_(None),
            SupportTicket.status.in_(active_statuses),
        )
        .order_by(SupportTicket.created_at.asc())
    )
    unassigned = (await session.execute(unassigned_stmt)).scalars().all()

    if not unassigned:
        return {
            "total_assigned": 0,
            "assigned": {},
            "message": "No unassigned tickets to auto-allot",
        }

    if not mentors:
        raise HTTPException(
            status_code=400,
            detail="No mentors available to auto-allot tickets",
        )

    count_stmt = (
        select(SupportTicket.assigned_to, func.count(SupportTicket.id))
        .where(
            SupportTicket.assigned_to.isnot(None),
            SupportTicket.status.in_(active_statuses),
        )
        .group_by(SupportTicket.assigned_to)
    )
    count_rows = (await session.execute(count_stmt)).all()
    initial_counts = {mentor_id: count for mentor_id, count in count_rows}

    assignments = balance_assignments(
        mentor_ids=[m.id for m in mentors],
        initial_counts=initial_counts,
        ticket_ids=[t.id for t in unassigned],
    )

    tickets_by_id = {t.id: t for t in unassigned}
    assigned_by_mentor: Dict[str, int] = {}
    now = datetime.utcnow()
    for ticket_id, mentor_id in assignments:
        ticket = tickets_by_id[ticket_id]
        ticket.assigned_to = mentor_id
        if ticket.status == TicketStatus.OPEN:
            ticket.status = TicketStatus.ASSIGNED
        ticket.updated_at = now
        assigned_by_mentor[str(mentor_id)] = assigned_by_mentor.get(str(mentor_id), 0) + 1
        session.add(ticket)

    from app.services.notification.notification_service import notification_service
    from app.socket.manager import emit_notification, _serialize_notification

    mentor_map = {m.id: m for m in mentors}
    notices = []
    for mentor_id_str, count in assigned_by_mentor.items():
        notice = await notification_service.create(
            session,
            recipient_id=uuid.UUID(mentor_id_str),
            sender_id=admin.id,
            n_type="ticket_assignment",
            title="New tickets auto-assigned",
            body=f"{count} support ticket{'s' if count != 1 else ''} were auto-assigned to you.",
            payload={"route": "/tickets"},
        )
        notices.append(notice)

    await session.commit()

    for notice in notices:
        await emit_notification(str(notice.recipient_id), _serialize_notification(notice))

    return {
        "total_assigned": len(assignments),
        "assigned": {
            mentor_id_str: {
                "mentor_name": mentor_map[uuid.UUID(mentor_id_str)].full_name,
                "count": count,
            }
            for mentor_id_str, count in assigned_by_mentor.items()
        },
        "message": (
            f"Auto-allotted {len(assignments)} ticket(s) "
            f"to {len(assigned_by_mentor)} mentor(s)"
        ),
    }


@router.delete("/users/{user_id}", status_code=204)
async def admin_delete_user(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Delete a user account (admin only). Irreversible."""
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == UserRole.SYSTEM_ADMIN:
        raise HTTPException(status_code=403, detail="Cannot delete system admin accounts")
    await audit_service.log(
        session,
        action="user.deleted",
        resource="user",
        user_id=_admin.id,
        user_email=_admin.email,
        resource_id=str(user_id),
        details={"deleted_email": user.email, "deleted_role": user.role},
    )
    from app.models.notification import Notification
    from sqlalchemy import delete as sql_delete, update as sql_update, or_ as sql_or

    await session.execute(
        sql_update(User).where(User.mentor_id == user_id).values(mentor_id=None)
    )
    await session.execute(
        sql_delete(Notification).where(
            sql_or(
                Notification.recipient_id == user_id,
                Notification.sender_id == user_id,
            )
        )
    )
    await session.delete(user)
    await session.commit()
    return None


@router.get("/system")
async def admin_system_info(
    _admin: User = Depends(require_admin),
):
    """Get system configuration and health information."""
    from app.database import engine
    from sqlalchemy import text

    db_status = "unknown"
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception:
        db_status = "disconnected"

    return {
        "app": {
            "name": settings.APP_NAME,
            "version": settings.VERSION,
            "environment": settings.APP_ENV,
        },
        "database": {
            "url": str(settings.DATABASE_URL).split("@")[-1],
            "status": db_status,
        },
        "features": {
            "admin_dashboard": settings.ENABLE_ADMIN_DASHBOARD,
            "document_verification": settings.ENABLE_DOCUMENT_VERIFICATION,
            "rag_search": settings.ENABLE_RAG_SEARCH,
            "escalation_agent": settings.ENABLE_ESCALATION_AGENT,
        },
    }


@router.get("/analytics")
async def admin_analytics(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Get real-time analytics data for admin dashboard."""
    # Admission funnel
    applied_count = (
        await session.execute(
            select(func.count(User.id)).where(
                User.admission_status.in_([
                    AdmissionStatus.APPLIED.value,
                    AdmissionStatus.DOCUMENTS_UPLOADED.value,
                    AdmissionStatus.DOCUMENTS_VERIFIED.value,
                ])
            )
        )
    ).scalar() or 0
    docs_uploaded_count = (
        await session.execute(
            select(func.count(User.id)).where(
                User.admission_status.in_([
                    AdmissionStatus.DOCUMENTS_UPLOADED.value,
                    AdmissionStatus.DOCUMENTS_VERIFIED.value,
                ])
            )
        )
    ).scalar() or 0
    verified_count = (
        await session.execute(
            select(func.count(User.id)).where(
                User.admission_status == AdmissionStatus.DOCUMENTS_VERIFIED.value
            )
        )
    ).scalar() or 0
    approved_count = (
        await session.execute(
            select(func.count(User.id)).where(User.admission_status == AdmissionStatus.APPROVED.value)
        )
    ).scalar() or 0
    enrolled_count = (
        await session.execute(
            select(func.count(User.id)).where(User.admission_status == AdmissionStatus.ENROLLED.value)
        )
    ).scalar() or 0

    total_applicants = applied_count + approved_count + enrolled_count or 1

    # Department distribution from admission applications
    app_stmt = select(AdmissionApplication.program_choice, func.count(AdmissionApplication.id)).group_by(AdmissionApplication.program_choice)
    app_result = await session.execute(app_stmt)
    dept_rows = app_result.all()

    dept_total = sum(count for _, count in dept_rows) or 1
    departments = [
        {"dept": prog or "Unspecified", "count": count, "pct": round(count / dept_total * 100)}
        for prog, count in sorted(dept_rows, key=lambda x: x[1], reverse=True)
    ]

    return {
        "funnel": {
            "applied": {"count": applied_count, "pct": round(applied_count / total_applicants * 100)},
            "documents_uploaded": {"count": docs_uploaded_count, "pct": round(docs_uploaded_count / total_applicants * 100)},
            "verified": {"count": verified_count, "pct": round(verified_count / total_applicants * 100)},
            "approved": {"count": approved_count, "pct": round(approved_count / total_applicants * 100)},
            "enrolled": {"count": enrolled_count, "pct": round(enrolled_count / total_applicants * 100)},
        },
        "departments": departments,
    }


@router.get("/students/{user_id}/documents")
async def admin_get_student_documents(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Get all documents uploaded by a specific student (admin only)."""
    student = await session.get(User, user_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    doc_stmt = (
        select(Document)
        .where(Document.user_id == user_id)
        .order_by(Document.created_at.desc())
    )
    doc_result = await session.execute(doc_stmt)
    documents = doc_result.scalars().all()

    return {
        "student": {
            "id": str(student.id),
            "full_name": student.full_name,
            "email": student.email,
        },
        "documents": [
            {
                "id": str(doc.id),
                "original_filename": doc.original_filename,
                "file_type": doc.file_type,
                "file_size_bytes": doc.file_size_bytes,
                "document_type": doc.document_type,
                "status": doc.status,
                "ocr_text": doc.ocr_text,
                "ocr_confidence": doc.ocr_confidence,
                "rejection_reason": doc.rejection_reason,
                "verified_by": str(doc.verified_by) if doc.verified_by else None,
                "verified_at": doc.verified_at.isoformat() if doc.verified_at else None,
                "created_at": doc.created_at.isoformat() if doc.created_at else None,
            }
            for doc in documents
        ],
    }


# ─── DOCUMENT VERIFICATION SUMMARY ─────────────────────────────────────────

@router.get("/students/document-summary", response_model=list[StudentDocumentSummary])
async def admin_student_document_summary(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Per-student document verification summary for the admin review list.

    Returns one row per student (student role) with counts of verified /
    rejected / pending documents, computed in a single grouped query so the
    frontend never needs to fetch every document to render the list.
    """
    pending_statuses = [
        DocumentStatus.UPLOADED,
        DocumentStatus.PROCESSING,
        DocumentStatus.EXTRACTION_COMPLETED,
    ]
    statement = (
        select(
            User.id,
            User.full_name,
            User.email,
            User.admission_id,
            User.admission_status,
            func.coalesce(func.count(Document.id), 0),
            func.coalesce(
                func.sum(case((Document.status == DocumentStatus.VERIFIED, 1), else_=0)), 0
            ),
            func.coalesce(
                func.sum(case((Document.status == DocumentStatus.REJECTED, 1), else_=0)), 0
            ),
            func.coalesce(
                func.sum(case((Document.status.in_(pending_statuses), 1), else_=0)), 0
            ),
        )
        .outerjoin(Document, Document.user_id == User.id)
        .where(User.role == UserRole.STUDENT)
        .group_by(User.id)
        .order_by(User.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await session.execute(statement)
    out = []
    for row in result.all():
        admission_status = row[4]
        out.append(
            StudentDocumentSummary(
                id=row[0],
                full_name=row[1],
                email=row[2],
                admission_id=row[3],
                admission_status=(
                    getattr(admission_status, "value", admission_status)
                    if admission_status is not None
                    else None
                ),
                documents_total=int(row[5] or 0),
                documents_verified=int(row[6] or 0),
                documents_rejected=int(row[7] or 0),
                documents_pending=int(row[8] or 0),
            )
        )
    return out


@router.get("/verification-queue-count")
async def admin_verification_queue_count(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Count students who still have documents pending verification (admin sidebar badge)."""
    pending_statuses = [
        DocumentStatus.UPLOADED,
        DocumentStatus.PROCESSING,
        DocumentStatus.EXTRACTION_COMPLETED,
    ]
    count = (
        await session.execute(
            select(func.count(func.distinct(Document.user_id))).where(
                Document.status.in_(pending_statuses)
            )
        )
    ).scalar() or 0
    return {"count": count}


# ─── BOARD RESULT VERIFICATION ─────────────────────────────────────────────

@router.post("/board-result/lookup")
async def board_result_lookup(
    seat_number: str = Body(..., embed=True),
    mother_name: str = Body(..., embed=True),
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """
    Look up a student's board result by seat number and mother's name.
    Searches OCR-extracted fields from uploaded documents and admission applications.
    """
    if not seat_number or not mother_name:
        raise HTTPException(status_code=400, detail="Seat number and mother name are required")

    seat_number_upper = seat_number.strip().upper()
    mother_name_lower = mother_name.strip().lower()

    # Search OCR-extracted fields from uploaded documents
    doc_stmt = select(Document).where(Document.extracted_fields.isnot(None))
    doc_result = await session.execute(doc_stmt)
    all_docs = doc_result.scalars().all()

    for doc in all_docs:
        fields = doc.extracted_fields or {}
        extracted_seat = str(
            fields.get("seat_number") or fields.get("roll_number") or fields.get("seat_no") or ""
        ).strip().upper()
        extracted_mother = str(
            fields.get("mother_name") or fields.get("mother") or fields.get("mothers_name") or ""
        ).strip().lower()

        seat_match = seat_number_upper in extracted_seat or extracted_seat in seat_number_upper
        mother_match = extracted_mother and _fuzzy_name_match(mother_name_lower, extracted_mother)

        if seat_match and mother_match and doc.user_id:
            student = await session.get(User, doc.user_id)
            app_res = await session.execute(
                select(AdmissionApplication).where(AdmissionApplication.user_id == doc.user_id)
            )
            app = app_res.scalar_one_or_none()
            return {
                "found": True,
                "verification_status": "matched",
                "student": {
                    "id": str(student.id) if student else None,
                    "full_name": student.full_name if student else fields.get("student_name"),
                    "email": student.email if student else None,
                    "admission_status": (student.admission_status.value if hasattr(student.admission_status, "value") else str(student.admission_status)) if student else None,
                },
                "board_data": {
                    "seat_number": fields.get("seat_number") or fields.get("roll_number", seat_number),
                    "student_name": fields.get("student_name") or fields.get("name"),
                    "mother_name": fields.get("mother_name") or fields.get("mother"),
                    "board": fields.get("board") or doc.document_type_display,
                    "percentage": fields.get("percentage") or fields.get("total_percentage"),
                    "marks": fields.get("marks") or fields.get("total_marks"),
                    "year": fields.get("year") or fields.get("exam_year"),
                    "result": fields.get("result", "Pass"),
                },
                "document_id": str(doc.id),
                "document_type": doc.document_type_display or doc.document_type,
                "document_status": doc.status.value,
                "ocr_confidence": doc.ocr_confidence,
                "application_data": {
                    "program_choice": app.program_choice if app else None,
                    "percentage_10": app.percentage_10 if app else None,
                    "percentage_12": app.percentage_12 if app else None,
                } if app else None,
            }

    # Fallback: check admission applications for guardian name match
    app_stmt = select(AdmissionApplication)
    app_result = await session.execute(app_stmt)
    for app in app_result.scalars().all():
        guardian = (app.guardian_name or "").strip().lower()
        if guardian and _fuzzy_name_match(mother_name_lower, guardian):
            student = await session.get(User, app.user_id)
            return {
                "found": True,
                "verification_status": "partial_match",
                "note": "Matched via application guardian name — seat number not confirmed via OCR",
                "student": {
                    "id": str(student.id) if student else None,
                    "full_name": student.full_name if student else app.full_name,
                    "email": student.email if student else app.email,
                    "admission_status": (student.admission_status.value if hasattr(student.admission_status, "value") else str(student.admission_status)) if student else None,
                },
                "board_data": {
                    "seat_number": seat_number,
                    "student_name": app.full_name,
                    "mother_name": app.guardian_name,
                    "board": app.board_12 or app.board_10,
                    "percentage": app.percentage_12 or app.percentage_10,
                    "result": "Pending OCR Verification",
                },
                "application_data": {
                    "program_choice": app.program_choice,
                    "percentage_10": app.percentage_10,
                    "percentage_12": app.percentage_12,
                    "board_10": app.board_10,
                    "board_12": app.board_12,
                },
            }

    return {
        "found": False,
        "verification_status": "not_found",
        "message": (
            f"No student found with seat number '{seat_number}' and mother name '{mother_name}'. "
            "Ensure the student has uploaded their marksheet and OCR has been run on it."
        ),
    }


def _fuzzy_name_match(name1: str, name2: str, threshold: float = 0.6) -> bool:
    """Simple word-overlap fuzzy name matching."""
    if not name1 or not name2:
        return False
    words1 = set(re.sub(r"[^a-z\s]", "", name1).split())
    words2 = set(re.sub(r"[^a-z\s]", "", name2).split())
    if not words1 or not words2:
        return False
    overlap = len(words1 & words2)
    return overlap / max(len(words1), len(words2)) >= threshold


@router.get("/documents/{doc_id}/download")
async def admin_download_document(
    doc_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Download a student document as a file attachment (admin only)."""
    statement = select(Document).where(Document.id == doc_id)
    result = await session.execute(statement)
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if not os.path.exists(document.file_path):
        raise HTTPException(status_code=404, detail="File not found on server")

    return FileResponse(
        path=document.file_path,
        media_type=document.file_type or "application/octet-stream",
        filename=document.original_filename or document.filename,
        headers={
            "Content-Disposition": f'attachment; filename="{document.original_filename or document.filename}"'
        },
    )


@router.get("/all-documents")
async def admin_list_all_documents(
    status: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """List ALL documents across all students with student info (admin only)."""
    stmt = (
        select(Document, User)
        .outerjoin(User, Document.user_id == User.id)
        .order_by(Document.created_at.desc())
    )
    if status:
        stmt = stmt.where(Document.status == status.lower())
    stmt = stmt.offset(skip).limit(limit)
    result = await session.execute(stmt)
    rows = result.all()

    out = []
    for doc, student in rows:
        out.append({
            "id": str(doc.id),
            "original_filename": doc.original_filename,
            "file_type": doc.file_type,
            "file_size_bytes": doc.file_size_bytes,
            "document_type": doc.document_type,
            "document_type_display": doc.document_type_display,
            "classification_confidence": doc.classification_confidence,
            "status": doc.status.value,
            "ocr_confidence": doc.ocr_confidence,
            "rejection_reason": doc.rejection_reason,
            "verification_details": doc.verification_details,
            "verified_at": doc.verified_at.isoformat() if doc.verified_at else None,
            "created_at": doc.created_at.isoformat() if doc.created_at else None,
            "student": {
                "id": str(student.id) if student else None,
                "full_name": student.full_name if student else None,
                "email": student.email if student else None,
            },
        })
    return out
