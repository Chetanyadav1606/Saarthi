"""
Mentor router — assigned student management, notes, documents, admission, and communication.
All endpoints require mentor privileges.
"""

import os
import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Body, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, func

from app.database import get_session
from app.middleware.auth import require_mentor
from app.models.user import User, UserRole, AdmissionStatus
from app.models.document import Document, DocumentStatus
from app.schemas.user import UserRead
from app.schemas.document import DocumentRead, MentorDocumentVerify
from app.schemas.admission import AdmissionApplicationRead
from app.schemas.task import UserTaskWithDetails, OnboardingTaskRead
from app.services.core.task_service import get_user_tasks
from app.services.auth.authorization_service import authorization_service
from app.services.core.audit_service import audit_service
from app.services.core.cache_service import cache_service

router = APIRouter(prefix="/mentor", tags=["Mentor"])


async def _get_assigned_student(
    session: AsyncSession, mentor: User, student_id: uuid.UUID
) -> User:
    """Fetch a student and verify they are assigned to this mentor."""
    student = await session.get(User, student_id)
    if not student or student.role != UserRole.STUDENT or student.mentor_id != mentor.id:
        raise HTTPException(status_code=404, detail="Student not found or not assigned to you")
    return student


@router.get("/dashboard")
async def mentor_dashboard(
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Get mentor dashboard overview with stats and recent activity."""
    # Caching: TTL 30s per-mentor with invalidation on student assignment & notes (P2.6). Max stale window: 30s.
    async def _compute_dashboard():
        students_stmt = select(User).where(
            User.mentor_id == current_user.id,
            User.role == UserRole.STUDENT,
        ).order_by(User.full_name)
        result = await session.execute(students_stmt)
        students = result.scalars().all()

        enrolled = sum(1 for s in students if s.admission_status == AdmissionStatus.ENROLLED)
        pending = sum(1 for s in students if s.admission_status not in (AdmissionStatus.ENROLLED, AdmissionStatus.REJECTED))
        alerted = sum(1 for s in students if getattr(s, 'stage', '') == 'pre_admission' and s.admission_status == AdmissionStatus.NOT_APPLIED)

        return {
            "total_students": len(students),
            "enrolled": enrolled,
            "pending": pending,
            "needs_attention": alerted,
        }

    return await cache_service.get_or_set(f"mentor:dashboard:{current_user.id}", _compute_dashboard, ttl=30)


@router.get("/students", response_model=list[UserRead])
async def list_assigned_students(
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """List all students assigned to this mentor."""
    stmt = select(User).where(
        User.mentor_id == current_user.id,
        User.role == UserRole.STUDENT,
    ).order_by(User.full_name)
    result = await session.execute(stmt)
    return [UserRead.model_validate(u) for u in result.scalars().all()]


@router.get("/students/{student_id}", response_model=UserRead)
async def get_student_detail(
    student_id: uuid.UUID,
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Get detailed profile of an assigned student."""
    student = await _get_assigned_student(session, current_user, student_id)
    return UserRead.model_validate(student)


@router.get("/students/{student_id}/tasks", response_model=list[UserTaskWithDetails])
async def get_student_tasks(
    student_id: uuid.UUID,
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Get read-only onboarding task list of an assigned student (A-32, W6-06)."""
    student = await _get_assigned_student(session, current_user, student_id)
    user_tasks = await get_user_tasks(session, student.id)
    result = []
    for ut in user_tasks:
        task_read = OnboardingTaskRead.model_validate(ut.task) if ut.task else None
        result.append(
            UserTaskWithDetails(
                id=ut.id,
                status=ut.status,
                notes=ut.notes,
                completed_at=ut.completed_at,
                task=task_read,
            )
        )
    return result


@router.delete("/students/{student_id}")
async def remove_assigned_student(
    student_id: uuid.UUID,
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Remove a student from the mentor's assigned list."""
    student = await _get_assigned_student(session, current_user, student_id)
    student.mentor_id = None
    session.add(student)
    await audit_service.log(
        session,
        action="mentor.student_removed",
        resource="student",
        user_id=current_user.id,
        user_email=current_user.email,
        resource_id=str(student_id),
        details={"student_id": str(student_id)},
    )
    await session.commit()
    await cache_service.delete(f"mentor:dashboard:{current_user.id}")
    await cache_service.delete(f"mentor:stats:{current_user.id}")
    return {"message": "Student removed from your assigned list"}


# ─── STUDENT DOCUMENTS (private review + verify/reject) ───────────────

@router.get("/students/{student_id}/documents", response_model=list[DocumentRead])
async def list_student_documents(
    student_id: uuid.UUID,
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """List all documents uploaded by an assigned student (mentor only)."""
    student = await _get_assigned_student(session, current_user, student_id)
    stmt = (
        select(Document)
        .where(Document.user_id == student.id)
        .order_by(Document.created_at.desc())
    )
    result = await session.execute(stmt)
    return [DocumentRead.model_validate(d) for d in result.scalars().all()]


@router.get("/students/{student_id}/documents/{doc_id}/file")
async def serve_student_document_file(
    student_id: uuid.UUID,
    doc_id: uuid.UUID,
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Serve an assigned student's document file for private review (mentor only)."""
    student = await _get_assigned_student(session, current_user, student_id)
    document = await session.get(Document, doc_id)
    if not document or document.user_id != student.id:
        raise HTTPException(status_code=404, detail="Document not found")
    if not await authorization_service.can_mentor_view_document(
        session, current_user, document, student=student
    ):
        raise HTTPException(status_code=403, detail="Access denied")
    if not os.path.exists(document.file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")
    return FileResponse(
        path=document.file_path,
        media_type=document.file_type,
        filename=document.original_filename,
    )


@router.patch("/students/{student_id}/documents/{doc_id}/verify", response_model=DocumentRead)
async def verify_student_document(
    student_id: uuid.UUID,
    doc_id: uuid.UUID,
    verification: MentorDocumentVerify,
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Recommend approval or reject an assigned student's document with mentor guidance.

    Two-step flow: a mentor "accept" records a recommendation in
    ``verification_details.mentor_review`` and leaves the official status
    untouched — only an admin confirm (documents verify endpoint) sets
    VERIFIED. A mentor rejection still sets REJECTED so the student
    re-uploads; the final VERIFIED still requires admin confirmation.
    """
    student = await _get_assigned_student(session, current_user, student_id)
    document = await session.get(Document, doc_id)
    if not document or document.user_id != student.id:
        raise HTTPException(status_code=404, detail="Document not found")

    if verification.status not in (DocumentStatus.VERIFIED, DocumentStatus.REJECTED):
        raise HTTPException(status_code=400, detail="Status must be 'verified' or 'rejected'")

    from app.services.notification.notification_service import notification_service
    from app.socket.manager import emit_notification, _serialize_notification
    from app.services.core.audit_service import audit_service

    if verification.status == DocumentStatus.REJECTED:
        document.status = DocumentStatus.REJECTED
        document.verified_by = current_user.id
        document.verified_at = datetime.utcnow()
        parts = []
        if verification.rejection_reason:
            parts.append(f"Reason: {verification.rejection_reason.strip()}")
        if verification.fix_guidance:
            parts.append(f"How to fix: {verification.fix_guidance.strip()}")
        if verification.request_resubmission:
            parts.append("Please fix the issue and re-upload the document.")
        if not parts:
            parts.append("Please fix the issue and re-upload the document.")
        document.rejection_reason = "\n".join(parts)
        session.add(document)
        await audit_service.log(
            session, action="document.rejected", resource="documents",
            user_id=current_user.id, user_email=current_user.email,
            resource_id=str(document.id),
            details={"owner_id": str(student.id), "by": "mentor"},
        )
        title = "Document rejected — please re-upload"
        body = (
            f"Your document '{document.original_filename}' was rejected by "
            f"your mentor {current_user.full_name}.\n{document.rejection_reason}"
        )
        payload = {"route": "/documents"}
    else:
        details = dict(document.verification_details or {})
        details["mentor_review"] = {
            "recommendation": "verified",
            "by": str(current_user.id),
            "by_name": current_user.full_name,
            "at": datetime.utcnow().isoformat(),
        }
        document.verification_details = details
        document.rejection_reason = None
        session.add(document)
        await audit_service.log(
            session, action="document.mentor_reviewed", resource="documents",
            user_id=current_user.id, user_email=current_user.email,
            resource_id=str(document.id),
            details={"owner_id": str(student.id), "recommendation": "verified"},
        )
        title = "Document reviewed by mentor"
        body = (
            f"Your document '{document.original_filename}' was reviewed by "
            f"your mentor {current_user.full_name} and recommended for approval. "
            f"Final verification by the admissions team is pending."
        )
        payload = {"route": "/documents"}

    notice = await notification_service.create(
        session,
        recipient_id=student.id,
        sender_id=current_user.id,
        n_type="document_review",
        title=title,
        body=body,
        payload=payload,
    )

    await session.commit()
    await session.refresh(document)
    await emit_notification(str(notice.recipient_id), _serialize_notification(notice))

    return DocumentRead.model_validate(document)


# ─── STUDENT ADMISSION FORM (private review) ──────────────────────────

@router.get("/students/{student_id}/application", response_model=AdmissionApplicationRead)
async def get_student_application(
    student_id: uuid.UUID,
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Get the admission application of an assigned student (mentor only)."""
    student = await _get_assigned_student(session, current_user, student_id)

    from app.models.admission_application import AdmissionApplication
    from app.services.admission.admission_assistant_service import application_to_dict

    stmt = select(AdmissionApplication).where(AdmissionApplication.user_id == student.id)
    result = await session.execute(stmt)
    application = result.scalar_one_or_none()
    if not application:
        raise HTTPException(status_code=404, detail="Student has not submitted an admission application yet")
    return AdmissionApplicationRead.model_validate(application_to_dict(application))


@router.post("/students/{student_id}/notes")
async def add_mentor_note(
    student_id: uuid.UUID,
    note: str = Body(..., description="The mentor note content."),
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Add a mentor note for an assigned student."""
    await _get_assigned_student(session, current_user, student_id)

    from app.models.mentor_note import MentorNote
    note_entry = MentorNote(
        mentor_id=current_user.id,
        student_id=student_id,
        content=note,
    )
    session.add(note_entry)
    await session.commit()
    await cache_service.delete(f"mentor:stats:{current_user.id}")
    return {"message": "Note added successfully"}


@router.get("/notes")
async def list_mentor_notes(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """List notes written by current mentor for assigned students with pagination."""
    from app.models.mentor_note import MentorNote

    stmt = (
        select(MentorNote, User.full_name, User.email)
        .join(User, MentorNote.student_id == User.id)
        .where(MentorNote.mentor_id == current_user.id)
        .order_by(MentorNote.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await session.execute(stmt)
    rows = result.all()
    return [
        {
            "id": str(note.id),
            "student_name": full_name or "Unknown",
            "student_email": email or "",
            "content": note.content,
            "created_at": note.created_at.isoformat(),
        }
        for note, full_name, email in rows
    ]


@router.get("/students/{student_id}/notes")
async def get_student_notes(
    student_id: uuid.UUID,
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Get all mentor notes for an assigned student."""
    from app.models.mentor_note import MentorNote
    _student = await _get_assigned_student(session, current_user, student_id)
    stmt = select(MentorNote).where(
        MentorNote.student_id == student_id,
        MentorNote.mentor_id == current_user.id,
    ).order_by(MentorNote.created_at.desc())
    result = await session.execute(stmt)
    notes = result.scalars().all()
    return [
        {
            "id": str(n.id),
            "content": n.content,
            "created_at": n.created_at.isoformat(),
        }
        for n in notes
    ]


@router.get("/stats")
async def mentor_stats(
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Get mentor summary statistics with a single grouped task aggregate."""
    # Caching: TTL 30s per-mentor with invalidation on notes and reviews (P2.6). Max stale window: 30s.
    async def _compute_stats():
        from sqlalchemy import case
        from app.models.mentor_note import MentorNote
        from app.models.task import UserTask, TaskStatus

        stmt = (
            select(
                User.id,
                User.admission_status,
                func.count(UserTask.id).label("total_tasks"),
                func.count(case((UserTask.status == TaskStatus.COMPLETED, 1))).label("completed_tasks"),
            )
            .outerjoin(UserTask, UserTask.user_id == User.id)
            .where(
                User.mentor_id == current_user.id,
                User.role == UserRole.STUDENT,
            )
            .group_by(User.id, User.admission_status)
        )
        result = await session.execute(stmt)
        rows = result.all()

        enrolled = sum(1 for _, status, _, _ in rows if status == AdmissionStatus.ENROLLED)
        pending = sum(
            1 for _, status, _, _ in rows
            if status not in (AdmissionStatus.ENROLLED, AdmissionStatus.REJECTED)
        )

        at_risk = 0
        progress_values = []
        for _, _, total_tasks, completed_tasks in rows:
            if total_tasks > 0:
                pct = round(completed_tasks / total_tasks * 100)
                progress_values.append(pct)
                if pct < 30:
                    at_risk += 1
            else:
                progress_values.append(0)
                at_risk += 1

        avg_progress = round(sum(progress_values) / len(progress_values)) if progress_values else 0

        # Notes count
        notes_stmt = select(func.count(MentorNote.id)).where(MentorNote.mentor_id == current_user.id)
        notes_result = await session.execute(notes_stmt)
        notes_count = notes_result.scalar() or 0

        return {
            "total_students": len(rows),
            "enrolled": enrolled,
            "pending": pending,
            "at_risk": at_risk,
            "meetings_scheduled": 0,
            "notes_count": notes_count,
            "avg_progress": avg_progress,
        }

    return await cache_service.get_or_set(f"mentor:stats:{current_user.id}", _compute_stats, ttl=30)
