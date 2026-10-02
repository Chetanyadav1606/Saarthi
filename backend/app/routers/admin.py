"""
Admin router — dashboard, system stats, user management, and application review.
All endpoints require admin privileges.
"""

import os
import uuid
import re
from typing import Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Body
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import case
from sqlmodel import select, func, or_

from app.database import get_session
from app.schemas.user import UserRead, UserUpdate
from app.middleware.auth import require_admin
from app.models.user import User, UserRole, AdmissionStatus
from app.models.document import Document, DocumentStatus
from app.models.task import UserTask, TaskStatus
from app.models.ticket import SupportTicket, TicketStatus
from app.models.conversation import Conversation
from app.models.knowledge import KnowledgeEntry
from app.models.admission_application import AdmissionApplication
from app.config import get_settings
from app.schemas.document import DocumentRead
from app.schemas.document import DocumentRead, StudentDocumentSummary
from app.services.auth.rbac_service import assign_role_to_user

router = APIRouter(prefix="/admin", tags=["Admin"])
settings = get_settings()


@router.get("/dashboard")
async def admin_dashboard(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Get aggregated dashboard statistics for the admin panel."""
    # User counts by role
    total_users = (await session.execute(select(func.count(User.id)))).scalar() or 0
    student_count = (
        await session.execute(
            select(func.count(User.id)).where(User.role == UserRole.STUDENT)
        )
    ).scalar() or 0
    admin_count = (
        await session.execute(
            select(func.count(User.id)).where(User.role == UserRole.ADMIN)
        )
    ).scalar() or 0
    mentor_count = (
        await session.execute(
            select(func.count(User.id)).where(User.role == UserRole.MENTOR)
        )
    ).scalar() or 0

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

    # Document counts
    total_docs = (await session.execute(select(func.count(Document.id)))).scalar() or 0
    pending_docs = (
        await session.execute(
            select(func.count(Document.id)).where(
                Document.status == "uploaded"
            )
        )
    ).scalar() or 0

    # Task completion stats
    total_tasks = (await session.execute(select(func.count(UserTask.id)))).scalar() or 0
    completed_tasks = (
        await session.execute(
            select(func.count(UserTask.id)).where(
                UserTask.status == TaskStatus.COMPLETED
            )
        )
    ).scalar() or 0

    # Ticket stats
    open_tickets = (
        await session.execute(
            select(func.count(SupportTicket.id)).where(
                SupportTicket.status == TicketStatus.OPEN
            )
        )
    ).scalar() or 0

    # Conversation stats
    total_convs = (
        await session.execute(select(func.count(Conversation.id)))
    ).scalar() or 0

    # Knowledge base
    total_kb = (
        await session.execute(select(func.count(KnowledgeEntry.id)))
    ).scalar() or 0

    data = {
        "users": {
            "total": total_users,
            "students": student_count,
            "admins": admin_count,
            "mentors": mentor_count,
        },
        "admissions": {
            "applied": applied_count,
            "documents_uploaded": docs_uploaded_count,
            "verified": verified_count,
            "approved": approved_count,
            "enrolled": enrolled_count,
        },
        "documents": {
            "total": total_docs,
            "pending_verification": pending_docs,
        },
        "tasks": {
            "total": total_tasks,
            "completed": completed_tasks,
            "completion_rate": round(completed_tasks / total_tasks * 100, 1)
            if total_tasks > 0
            else 0,
        },
        "tickets": {
            "open": open_tickets,
        },
        "conversations": {
            "total": total_convs,
        },
        "knowledge_base": {
            "total_entries": total_kb,
        },
    }
    return data


@router.get("/dashboard/refresh")
async def admin_dashboard_refresh(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Refresh admin dashboard statistics on demand."""
    return await admin_dashboard(session=session, _admin=_admin)


from datetime import timedelta
from fastapi.responses import StreamingResponse
import csv
import io

@router.get("/analytics")
async def admin_analytics(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Detailed analytics for charts and reporting."""
    now = datetime.utcnow()
    thirty_days_ago = now - timedelta(days=30)
    
    # Registrations per day (last 30 days)
    stmt = (
        select(func.date(User.created_at).label("date"), func.count(User.id))
        .where(User.created_at >= thirty_days_ago)
        .where(User.role == UserRole.STUDENT)
        .group_by(func.date(User.created_at))
        .order_by(func.date(User.created_at))
    )
    result = await session.execute(stmt)
    registrations = [{"date": str(row[0]), "count": row[1]} for row in result.all()]
    
    # Document processing stats
    stmt_docs = (
        select(Document.status, func.count(Document.id))
        .group_by(Document.status)
    )
    res_docs = await session.execute(stmt_docs)
    doc_stats = {str(row[0].value if hasattr(row[0], 'value') else row[0]): row[1] for row in res_docs.all()}
    
    total_docs = sum(doc_stats.values())
    success_rate = 0
    if total_docs > 0:
        success = doc_stats.get("verified", 0) + doc_stats.get("extraction_completed", 0)
        success_rate = round((success / total_docs) * 100, 1)

    return {
        "registrations_last_30_days": registrations,
        "document_processing": {
            "breakdown": doc_stats,
            "success_rate": success_rate
        }
    }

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
    """List all student applications with optional filters."""
    statement = (
        select(User)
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
    students = result.scalars().all()

    applications = []
    for student in students:
        # Get application data
        app_stmt = select(AdmissionApplication).where(
            AdmissionApplication.user_id == student.id
        )
        app_result = await session.execute(app_stmt)
        app = app_result.scalar_one_or_none()

        # Get document count
        doc_stmt = select(func.count(Document.id)).where(
            Document.user_id == student.id
        )
        doc_count = (await session.execute(doc_stmt)).scalar() or 0

        # Filter by search done on DB level

        applications.append({
            "id": str(student.id),
            "full_name": student.full_name,
            "email": student.email,
            "phone": student.phone,
            "role": student.role,
            "admission_status": student.admission_status,
            "stage": student.stage,
            "created_at": student.created_at.isoformat() if student.created_at else None,
            "program_choice": app.program_choice if app else None,
            "pipeline_percent": app.pipeline_percent if app else 0,
            "document_count": doc_count,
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
        select(UserTask)
        .where(UserTask.user_id == user_id)
        .order_by(UserTask.created_at.desc())
    )
    task_result = await session.execute(task_stmt)
    tasks = task_result.scalars().all()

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
                "verified_by": str(doc.verified_by) if doc.verified_by else None,
                "verified_at": doc.verified_at.isoformat() if doc.verified_at else None,
                "created_at": doc.created_at.isoformat() if doc.created_at else None,
            }
            for doc in documents
        ],
        "tasks": [
            {
                "id": str(t.id),
                "title": t.title,
                "status": t.status,
                "due_date": t.due_date.isoformat() if t.due_date else None,
            }
            for t in tasks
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
    student.admission_status = AdmissionStatus.APPROVED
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
    await session.commit()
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
    student.admission_status = AdmissionStatus.REJECTED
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
    await session.commit()
    await emit_notification(str(notice.recipient_id), _serialize_notification(notice))
    
    return {"message": "Application rejected", "student_id": str(user_id)}


@router.post("/applications/{user_id}/request-reupload")
async def request_reupload(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """Request a student to re-upload documents."""
    student = await session.get(User, user_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    student.admission_status = AdmissionStatus.DOCUMENTS_UPLOADED
    student.updated_at = datetime.utcnow()
    session.add(student)
    
    from app.services.notification.notification_service import notification_service
    from app.socket.manager import emit_notification, _serialize_notification
    
    notice = await notification_service.create(
        session,
        recipient_id=student.id,
        sender_id=admin.id,
        n_type="system_alert",
        title="Document Re-upload Requested",
        body="The admissions team has requested you to re-upload some documents. Please check your verification status.",
        payload={"route": "/documents"},
    )
    await session.commit()
    await emit_notification(str(notice.recipient_id), _serialize_notification(notice))
    
    return {"message": "Re-upload requested", "student_id": str(user_id)}


def _build_ai_verification(application, documents):
    """Build AI verification summary comparing application data with documents using cross_verifier."""
    if not application:
        return {
            "overall_confidence": 0,
            "recommendation": "NO_APPLICATION",
            "checks": [],
            "field_checks": [],
            "cross_doc_checks": [],
            "discrepancies": [],
            "missing_documents": ["Application not submitted"],
            "documents_uploaded": len(documents),
            "documents_verified": 0,
        }

    from app.services.cross_verifier import cross_verifier

    canonical = cross_verifier._extract_canonical_fields(documents)
    cross_doc_checks = cross_verifier.verify_cross_documents(canonical)
    field_checks = cross_verifier.verify_student_against_documents(application, canonical)
    score = cross_verifier.compute_weighted_verification_score(field_checks, cross_doc_checks)
    overall = int(score * 100)

    # Discrepancies
    discrepancies = [
        f for f in field_checks if not f.get("verified") and f.get("student_value")
    ]

    # Required documents check
    doc_types_needed = [
        "ssc_marksheet", "hsc_marksheet", "aadhaar", "photograph",
        "mht_cet_scorecard", "domicile"
    ]
    doc_types_uploaded = {d.document_type for d in documents if d.document_type}
    missing_docs = [dt for dt in doc_types_needed if dt not in doc_types_uploaded]

    # Map field checks into standard UI checks
    checks = []
    for fc in field_checks:
        field_label = fc["field"].replace("_", " ").title()
        checks.append({
            "field": field_label,
            "status": "verified" if fc.get("verified") else "mismatch" if fc.get("student_value") else "missing",
            "confidence": fc.get("score", 0.0),
            "submitted_value": fc.get("student_value"),
            "extracted_value": fc.get("document_value"),
            "source_doc": fc.get("source_doc"),
            "category": fc.get("category"),
        })

    # Also check basic application fields
    for field_key, label in [
        ("email", "Email"),
        ("phone", "Phone"),
        ("program_choice", "Program Choice"),
        ("guardian_name", "Guardian Name"),
    ]:
        val = getattr(application, field_key, None)
        is_filled = bool(val and str(val).strip())
        checks.append({
            "field": label,
            "status": "verified" if is_filled else "missing",
            "confidence": 1.0 if is_filled else 0.0,
            "submitted_value": str(val) if is_filled else None,
            "extracted_value": None,
            "source_doc": "Student Application",
            "category": "contact",
        })

    if overall >= 85:
        recommendation = "APPROVE"
    elif overall >= 50:
        recommendation = "REVIEW_MANUALLY"
    else:
        recommendation = "REJECT"

    return {
        "overall_confidence": overall,
        "recommendation": recommendation,
        "verification_score": score,
        "completeness_score": application.pipeline_percent,
        "document_confidence": overall,
        "checks": checks,
        "field_checks": field_checks,
        "cross_doc_checks": cross_doc_checks,
        "discrepancies": discrepancies,
        "missing_documents": missing_docs,
        "documents_uploaded": len(documents),
        "documents_verified": sum(1 for d in documents if d.status == DocumentStatus.VERIFIED),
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
    await session.commit()
    return {
        "success": True,
        "message": f"Field '{field}' resolved successfully via '{action}'",
        "field": field,
        "action": action,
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
    """Update any user's profile including role changes, mentor assignment (admin only)."""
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
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """List all users with mentor role."""
    stmt = select(User).where(User.role == UserRole.MENTOR).order_by(User.full_name)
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
    stmt = select(Document).order_by(Document.created_at.desc())
    if status:
        stmt = stmt.where(Document.status == status)
    stmt = stmt.offset(skip).limit(limit)
    result = await session.execute(stmt)
    docs = result.scalars().all()

    out = []
    for doc in docs:
        student = await session.get(User, doc.user_id)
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
            "verified_at": doc.verified_at.isoformat() if doc.verified_at else None,
            "created_at": doc.created_at.isoformat() if doc.created_at else None,
            "student": {
                "id": str(student.id) if student else None,
                "full_name": student.full_name if student else None,
                "email": student.email if student else None,
            },
        })
    return out
