"""
Coordinator router — Department-specific admissions management.
All endpoints require department_coordinator privileges.
"""

import re
import uuid
from typing import Literal, Optional
from pydantic import BaseModel, field_validator
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, func

from app.database import get_session
from app.schemas.user import UserRead
from app.middleware.auth import require_coordinator
from app.models.user import User, UserRole, AdmissionStatus
from app.models.interview import Interview
from app.services.core.audit_service import audit_service
from app.services.core.cache_service import cache_service

router = APIRouter(prefix="/coordinator", tags=["Coordinator"])

# A-18: coordinators screen applications, but cannot perform the admin-only
# document-verification or enrollment transitions.
COORDINATOR_FORBIDDEN_STATUSES = frozenset(
    {AdmissionStatus.DOCUMENTS_VERIFIED, AdmissionStatus.ENROLLED}
)

# Recorded as users.screening_status, never as admission_status (W7-02).
COORDINATOR_SCREENING_DECISIONS = frozenset(
    {AdmissionStatus.APPROVED, AdmissionStatus.REJECTED}
)


def _enum_text(value) -> str:
    return value.value if hasattr(value, "value") else str(value)

# Guardrail: accept case-insensitive admission statuses from the frontend
# (frontend sends lowercase e.g. "approved"; enum values are UPPERCASE).
class StatusUpdate(BaseModel):
    status: AdmissionStatus

    @field_validator("status", mode="before")
    @classmethod
    def _coerce_status(cls, v):
        if isinstance(v, str):
            normalized = v.strip().upper()
            # Allow friendly alias "PENDING" -> DOCUMENTS_UPLOADED (review queue).
            if normalized == "PENDING":
                normalized = AdmissionStatus.DOCUMENTS_UPLOADED.value
            return normalized
        return v

class InterviewCreate(BaseModel):
    student_id: uuid.UUID
    date: str
    time: str
    panel: str
    program: str

    @field_validator("date", "time", "panel", "program", mode="before")
    @classmethod
    def _non_empty(cls, v, info):
        if not isinstance(v, str) or not v.strip():
            raise ValueError(f"{info.field_name} must be a non-empty string")
        return v.strip()

    @field_validator("date")
    @classmethod
    def _validate_date(cls, v: str) -> str:
        v = v.strip()
        m = re.match(r"^\d{4}-\d{2}-\d{2}$", v)
        if not m:
            raise ValueError("date must be in YYYY-MM-DD format")
        try:
            datetime.strptime(v, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError("date is not a valid calendar date")
        return v

    @field_validator("time")
    @classmethod
    def _validate_time(cls, v: str) -> str:
        v = v.strip()
        m12 = re.match(r"^(0?[1-9]|1[0-2]):[0-5][0-9]\s*(AM|PM|am|pm)$", v)
        m24 = re.match(r"^([01]?[0-9]|2[0-3]):[0-5][0-9]$", v)
        if not m12 and not m24:
            raise ValueError("time must be in valid format (e.g. '10:00 AM' or '14:30')")
        if m12:
            parts = v.split()
            time_part = parts[0]
            ampm = parts[1].upper()
            if len(time_part.split(":")[0]) == 1:
                time_part = f"0{time_part}"
            return f"{time_part} {ampm}"
        return v

# Guardrail: restrict interview transitions to known states only.
InterviewStatus = Literal["scheduled", "pending", "completed", "cancelled"]

class InterviewStatusUpdate(BaseModel):
    status: InterviewStatus


@router.get("/dashboard")
async def coordinator_dashboard(
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """Get department-level admission statistics."""
    dept = _coordinator.department
    if not dept:
        return {
            "total_applicants": 0,
            "pending_review": 0,
            "approved": 0,
            "enrolled": 0,
            "department_name": "Unassigned",
        }

    async def _compute_dashboard():
        # Single grouped / conditional aggregate query (A-29 / W6-01) - session safe
        stmt = select(
            func.count(User.id).label("total_applicants"),
            func.count(User.id).filter(
                User.admission_status == AdmissionStatus.DOCUMENTS_UPLOADED.value
            ).label("pending_review"),
            func.count(User.id).filter(
                User.admission_status == AdmissionStatus.APPROVED.value
            ).label("approved"),
            func.count(User.id).filter(
                User.admission_status == AdmissionStatus.ENROLLED.value
            ).label("enrolled"),
        ).where(
            User.role == UserRole.STUDENT,
            User.department == dept,
        )
        res = await session.execute(stmt)
        row = res.one()

        return {
            "total_applicants": row.total_applicants or 0,
            "pending_review": row.pending_review or 0,
            "approved": row.approved or 0,
            "enrolled": row.enrolled or 0,
            "department_name": dept,
        }

    cache_key = f"coordinator:dashboard:{_coordinator.id}"
    return await cache_service.get_or_set(cache_key, _compute_dashboard, ttl=30)


@router.get("/students", response_model=list[UserRead])
async def list_department_students(
    status: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """List students filtered by admission status and scoped to coordinator's department."""
    dept = _coordinator.department
    if not dept:
        return []

    stmt = select(User).where(User.role == UserRole.STUDENT, User.department == dept)
    if status:
        # Guardrail: normalize frontend lowercase ("approved") to enum values
        # ("APPROVED") and reject unknown values with a clear 422.
        normalized = status.strip().upper()
        if normalized == "PENDING":
            # "Pending review" queue = documents uploaded, awaiting decision.
            normalized = AdmissionStatus.DOCUMENTS_UPLOADED.value
        try:
            enum_status = AdmissionStatus(normalized)
        except ValueError:
            valid = sorted(e.value for e in AdmissionStatus)
            raise HTTPException(
                status_code=422,
                detail=f"Invalid status '{status}'. Valid values: {valid}",
            )
        stmt = stmt.where(User.admission_status == enum_status.value)
    stmt = stmt.order_by(User.created_at.desc()).offset(skip).limit(limit)
    result = await session.execute(stmt)
    return [UserRead.model_validate(u) for u in result.scalars().all()]


@router.get("/students/{student_id}", response_model=UserRead)
async def get_student_detail(
    student_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """Get detailed student profile within coordinator's department."""
    student = await session.get(User, student_id)
    if (
        not student
        or student.role != UserRole.STUDENT
        or not _coordinator.department
        or student.department != _coordinator.department
    ):
        raise HTTPException(status_code=404, detail="Student not found in your department")
    return UserRead.model_validate(student)


@router.patch("/students/{student_id}/status")
async def update_student_status(
    student_id: uuid.UUID,
    payload: StatusUpdate,
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """Update a student's admission status within coordinator's department."""
    student = await session.get(User, student_id)
    if (
        not student
        or student.role != UserRole.STUDENT
        or not _coordinator.department
        or student.department != _coordinator.department
    ):
        raise HTTPException(status_code=404, detail="Student not found in your department")
    if payload.status in COORDINATOR_FORBIDDEN_STATUSES:
        raise HTTPException(
            status_code=403,
            detail=(
                "Coordinators cannot set DOCUMENTS_VERIFIED or ENROLLED; "
                "this requires an admin action"
            ),
        )
    if payload.status in COORDINATOR_SCREENING_DECISIONS:
        # W7-02: a coordinator's approve/reject is a screening recommendation.
        # It never writes admission_status, so it cannot satisfy the admin
        # approval that enrollment requires (A-18, A-23).
        previous_screening = student.screening_status
        decision = payload.status.value
        student.screening_status = decision
        student.screened_by = _coordinator.id
        student.screened_at = datetime.utcnow()
        student.updated_at = student.screened_at
        session.add(student)
        await audit_service.log(
            session,
            action="coordinator.screening_recorded",
            resource="student",
            user_id=_coordinator.id,
            user_email=_coordinator.email,
            resource_id=str(student_id),
            details={
                "decision": decision,
                "previous_screening": previous_screening,
                "admission_status": _enum_text(student.admission_status),
                "department": _coordinator.department,
            },
        )
        await session.commit()
        await cache_service.delete(f"coordinator:dashboard:{_coordinator.id}")
        await cache_service.delete("admin:dashboard")
        return {
            "message": f"Screening recorded as {decision}; final approval is an admin action",
            "student_id": str(student_id),
            "screening_status": decision,
            "admission_status": _enum_text(student.admission_status),
        }

    old_status = student.admission_status
    student.admission_status = payload.status
    student.updated_at = datetime.utcnow()
    session.add(student)
    await audit_service.log(
        session,
        action="coordinator.status_updated",
        resource="student",
        user_id=_coordinator.id,
        user_email=_coordinator.email,
        resource_id=str(student_id),
        details={
            "old_status": old_status.value if hasattr(old_status, "value") else str(old_status),
            "new_status": payload.status.value if hasattr(payload.status, "value") else str(payload.status),
            "department": _coordinator.department,
        },
    )
    await session.commit()
    await cache_service.delete(f"coordinator:dashboard:{_coordinator.id}")
    await cache_service.delete("admin:dashboard")
    return {"message": f"Student status updated to {payload.status.value}", "student_id": str(student_id)}


@router.get("/interviews")
async def list_interviews(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """List scheduled interviews with pagination for coordinator's department."""
    dept = _coordinator.department
    if not dept:
        return []

    stmt = (
        select(Interview, User)
        .join(User, Interview.student_id == User.id)
        .where(User.department == dept)
        .order_by(Interview.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await session.execute(stmt)

    response = []
    for interview, user in result.all():
        data = interview.model_dump()
        # Guardrail: User has `full_name`, not `name` — fall back to email.
        data["student_name"] = user.full_name or user.email
        response.append(data)
    return response


@router.post("/interviews")
async def create_interview(
    payload: InterviewCreate,
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """Schedule a new interview within coordinator's department."""
    student = await session.get(User, payload.student_id)
    if (
        not student
        or student.role != UserRole.STUDENT
        or not _coordinator.department
        or student.department != _coordinator.department
    ):
        raise HTTPException(status_code=404, detail="Student not found in your department")

    # Conflict check 1: Student slot clash
    stmt_student = select(Interview).where(
        Interview.student_id == payload.student_id,
        Interview.date == payload.date,
        Interview.time == payload.time,
        Interview.status != "cancelled",
    )
    student_clash = (await session.execute(stmt_student)).scalars().first()
    if student_clash:
        raise HTTPException(
            status_code=409,
            detail=f"Student already has an interview scheduled on {payload.date} at {payload.time}",
        )

    # Conflict check 2: Panel slot clash
    stmt_panel = select(Interview).where(
        Interview.panel == payload.panel,
        Interview.date == payload.date,
        Interview.time == payload.time,
        Interview.status != "cancelled",
    )
    panel_clash = (await session.execute(stmt_panel)).scalars().first()
    if panel_clash:
        raise HTTPException(
            status_code=409,
            detail=f"Panel '{payload.panel}' already has an interview scheduled on {payload.date} at {payload.time}",
        )

    interview = Interview(
        student_id=payload.student_id,
        date=payload.date,
        time=payload.time,
        panel=payload.panel,
        program=payload.program,
        status="scheduled"
    )
    session.add(interview)
    await audit_service.log(
        session,
        action="interview.created",
        resource="interview",
        user_id=_coordinator.id,
        user_email=_coordinator.email,
        resource_id=str(interview.id),
        details={
            "student_id": str(payload.student_id),
            "date": payload.date,
            "time": payload.time,
            "panel": payload.panel,
            "program": payload.program,
            "department": _coordinator.department,
        },
    )

    from app.services.notification.notification_service import notification_service
    from app.socket.manager import emit_notification, _serialize_notification

    notice = await notification_service.create(
        session,
        recipient_id=student.id,
        sender_id=_coordinator.id,
        n_type="system_alert",
        title="Interview Scheduled",
        body=f"Your admission interview for {interview.program} has been scheduled on {interview.date} at {interview.time} with {interview.panel}.",
        payload={
            "route": "/dashboard",
            "interview_id": str(interview.id),
            "date": interview.date,
            "time": interview.time,
            "panel": interview.panel,
        },
    )

    await session.commit()
    await session.refresh(interview)
    await emit_notification(str(student.id), _serialize_notification(notice))
    return interview


@router.patch("/interviews/{interview_id}/status")
async def update_interview_status(
    interview_id: uuid.UUID,
    payload: InterviewStatusUpdate,
    session: AsyncSession = Depends(get_session),
    _coordinator: User = Depends(require_coordinator),
):
    """Update interview status (completed, cancelled, etc.) within coordinator's department."""
    interview = await session.get(Interview, interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    student = await session.get(User, interview.student_id)
    if (
        not student
        or not _coordinator.department
        or student.department != _coordinator.department
    ):
        raise HTTPException(status_code=404, detail="Interview not found in your department")

    old_status = interview.status
    interview.status = payload.status
    interview.updated_at = datetime.utcnow()
    session.add(interview)
    await audit_service.log(
        session,
        action="interview.updated",
        resource="interview",
        user_id=_coordinator.id,
        user_email=_coordinator.email,
        resource_id=str(interview_id),
        details={
            "old_status": old_status,
            "new_status": payload.status,
            "department": _coordinator.department,
        },
    )

    from app.services.notification.notification_service import notification_service
    from app.socket.manager import emit_notification, _serialize_notification

    notice = await notification_service.create(
        session,
        recipient_id=student.id,
        sender_id=_coordinator.id,
        n_type="system_alert",
        title=f"Interview {payload.status.capitalize()}",
        body=f"Your admission interview scheduled on {interview.date} at {interview.time} is now marked as {payload.status}.",
        payload={
            "route": "/dashboard",
            "interview_id": str(interview.id),
            "status": payload.status,
        },
    )

    await session.commit()
    await emit_notification(str(student.id), _serialize_notification(notice))
    return {"message": f"Interview status updated to {payload.status}", "interview_id": str(interview_id)}
