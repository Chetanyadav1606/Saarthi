"""
Coordinator router — Department-specific admissions management.
All endpoints require department_coordinator privileges.
"""

import uuid
from typing import Optional
from pydantic import BaseModel
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, func

from app.database import get_session
from app.schemas.user import UserRead
from app.middleware.auth import require_coordinator, get_current_user
from app.models.user import User, UserRole, AdmissionStatus
from app.models.interview import Interview

router = APIRouter(prefix="/coordinator", tags=["Coordinator"])

class StatusUpdate(BaseModel):
    status: AdmissionStatus

class InterviewCreate(BaseModel):
    student_id: uuid.UUID
    date: str
    time: str
    panel: str
    program: str

class InterviewStatusUpdate(BaseModel):
    status: str


@router.get("/dashboard")
async def coordinator_dashboard(
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """Get department-level admission statistics."""
    # Execute queries concurrently to prevent N+1-like waterfall latency
    results = await asyncio.gather(
        session.execute(select(func.count(User.id)).where(User.role == UserRole.STUDENT)),
        session.execute(select(func.count(User.id)).where(User.admission_status == AdmissionStatus.DOCUMENTS_UPLOADED.value, User.role == UserRole.STUDENT)),
        session.execute(select(func.count(User.id)).where(User.admission_status == AdmissionStatus.APPROVED.value, User.role == UserRole.STUDENT)),
        session.execute(select(func.count(User.id)).where(User.admission_status == AdmissionStatus.ENROLLED.value, User.role == UserRole.STUDENT))
    )

    total_applicants = results[0].scalar() or 0
    pending_review = results[1].scalar() or 0
    approved = results[2].scalar() or 0
    enrolled = results[3].scalar() or 0

    return {
        "total_applicants": total_applicants,
        "pending_review": pending_review,
        "approved": approved,
        "enrolled": enrolled,
    }


@router.get("/students", response_model=list[UserRead])
async def list_department_students(
    status: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """List students filtered by admission status."""
    stmt = select(User).where(User.role == UserRole.STUDENT)
    if status:
        stmt = stmt.where(User.admission_status == status)
    stmt = stmt.order_by(User.created_at.desc()).offset(skip).limit(limit)
    result = await session.execute(stmt)
    return [UserRead.model_validate(u) for u in result.scalars().all()]


@router.get("/students/{student_id}", response_model=UserRead)
async def get_student_detail(
    student_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """Get detailed student profile."""
    student = await session.get(User, student_id)
    if not student or student.role != UserRole.STUDENT:
        raise HTTPException(status_code=404, detail="Student not found")
    return UserRead.model_validate(student)


@router.patch("/students/{student_id}/status")
async def update_student_status(
    student_id: uuid.UUID,
    payload: StatusUpdate,
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """Update a student's admission status."""
    student = await session.get(User, student_id)
    if not student or student.role != UserRole.STUDENT:
        raise HTTPException(status_code=404, detail="Student not found")
    student.admission_status = payload.status
    student.updated_at = datetime.utcnow()
    session.add(student)
    await session.commit()
    return {"message": f"Student status updated to {payload.status.value}", "student_id": str(student_id)}


@router.get("/interviews")
async def list_interviews(
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """List all scheduled interviews."""
    stmt = select(Interview, User).join(User, Interview.student_id == User.id).order_by(Interview.created_at.desc())
    result = await session.execute(stmt)
    
    response = []
    for interview, user in result.all():
        data = interview.model_dump()
        data["student_name"] = user.full_name or user.name or user.email
        response.append(data)
    return response

@router.post("/interviews")
async def create_interview(
    payload: InterviewCreate,
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """Schedule a new interview."""
    student = await session.get(User, payload.student_id)
    if not student or student.role != UserRole.STUDENT:
        raise HTTPException(status_code=404, detail="Student not found")

    interview = Interview(
        student_id=payload.student_id,
        date=payload.date,
        time=payload.time,
        panel=payload.panel,
        program=payload.program,
        status="scheduled"
    )
    session.add(interview)
    await session.commit()
    await session.refresh(interview)
    return interview

@router.patch("/interviews/{interview_id}/status")
async def update_interview_status(
    interview_id: uuid.UUID,
    payload: InterviewStatusUpdate,
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """Update interview status (completed, cancelled, etc.)."""
    interview = await session.get(Interview, interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
        
    interview.status = payload.status
    interview.updated_at = datetime.utcnow()
    session.add(interview)
    await session.commit()
    return {"message": f"Interview status updated to {payload.status}", "interview_id": str(interview_id)}
