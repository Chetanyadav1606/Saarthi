"""
Mentor router — assigned student management, notes, and communication.
All endpoints require mentor privileges.
"""

import uuid
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, func

from app.database import get_session
from app.middleware.auth import require_mentor, get_current_user
from app.models.user import User, UserRole, AdmissionStatus
from app.schemas.user import UserRead

router = APIRouter(prefix="/mentor", tags=["Mentor"])


@router.get("/dashboard")
async def mentor_dashboard(
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Get mentor dashboard overview with stats and recent activity."""
    from app.models.task import UserTask, TaskStatus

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
    student = await session.get(User, student_id)
    if not student or student.mentor_id != current_user.id:
        raise HTTPException(status_code=404, detail="Student not found or not assigned to you")
    return UserRead.model_validate(student)


@router.delete("/students/{student_id}")
async def remove_assigned_student(
    student_id: uuid.UUID,
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Remove a student from the mentor's assigned list."""
    student = await session.get(User, student_id)
    if not student or student.mentor_id != current_user.id:
        raise HTTPException(status_code=404, detail="Student not found or not assigned to you")
    student.mentor_id = None
    session.add(student)
    await session.commit()
    return {"message": "Student removed from your assigned list"}


@router.post("/students/{student_id}/notes")
async def add_mentor_note(
    student_id: uuid.UUID,
    note: str = Body(..., description="The mentor note content."),
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Add a mentor note for an assigned student."""
    student = await session.get(User, student_id)
    if not student or student.mentor_id != current_user.id:
        raise HTTPException(status_code=404, detail="Student not found or not assigned to you")

    from app.models.mentor_note import MentorNote
    note_entry = MentorNote(
        mentor_id=current_user.id,
        student_id=student_id,
        content=note,
    )
    session.add(note_entry)
    await session.commit()
    return {"message": "Note added successfully"}


@router.get("/notes")
async def list_mentor_notes(
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """List all notes written by the current mentor for assigned students."""
    from app.models.mentor_note import MentorNote
    stmt = select(MentorNote).where(MentorNote.mentor_id == current_user.id).order_by(MentorNote.created_at.desc())
    result = await session.execute(stmt)
    notes = result.scalars().all()
    return [
        {
            "id": str(n.id),
            "student_id": str(n.student_id),
            "content": n.content,
            "created_at": n.created_at.isoformat(),
        }
        for n in notes
    ]


@router.get("/students/{student_id}/notes")
async def get_student_notes(
    student_id: uuid.UUID,
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Get all mentor notes for an assigned student."""
    from app.models.mentor_note import MentorNote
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
    """Get mentor summary statistics."""
    from app.models.mentor_note import MentorNote
    from app.models.task import UserTask, TaskStatus

    total_stmt = select(User).where(
        User.mentor_id == current_user.id,
        User.role == UserRole.STUDENT,
    )
    result = await session.execute(total_stmt)
    students = result.scalars().all()

    enrolled = sum(1 for s in students if s.admission_status == AdmissionStatus.ENROLLED)
    pending = sum(1 for s in students if s.admission_status not in (AdmissionStatus.ENROLLED, AdmissionStatus.REJECTED))

    # At-risk: students with low task completion
    at_risk = 0
    progress_values = []
    for s in students:
        tasks_stmt = select(UserTask).where(UserTask.user_id == s.id)
        tasks_result = await session.execute(tasks_stmt)
        tasks = tasks_result.scalars().all()
        if tasks:
            completed = sum(1 for t in tasks if t.status == TaskStatus.COMPLETED)
            pct = round(completed / len(tasks) * 100)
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
        "total_students": len(students),
        "enrolled": enrolled,
        "pending": pending,
        "at_risk": at_risk,
        "meetings_scheduled": 0,
        "notes_count": notes_count,
        "avg_progress": avg_progress,
    }


@router.get("/notes")
async def get_all_mentor_notes(
    current_user: User = Depends(require_mentor),
    session: AsyncSession = Depends(get_session),
):
    """Get all mentor notes written by this mentor."""
    from app.models.mentor_note import MentorNote

    stmt = (
        select(MentorNote, User.full_name, User.email)
        .join(User, MentorNote.student_id == User.id)
        .where(MentorNote.mentor_id == current_user.id)
        .order_by(MentorNote.created_at.desc())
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
