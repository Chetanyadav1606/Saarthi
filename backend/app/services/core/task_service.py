"""
Task service — business logic for managing onboarding tasks and student assignments.
"""

import uuid
from datetime import datetime
from typing import List, Optional

from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from fastapi import HTTPException

from app.models.task import OnboardingTask, UserTask, TaskStatus


async def create_onboarding_task(
    session: AsyncSession, task_data: dict
) -> OnboardingTask:
    """Create a new onboarding task template."""
    task = OnboardingTask(**task_data)
    session.add(task)
    await session.flush()
    return task


async def get_all_onboarding_tasks(
    session: AsyncSession,
    limit: Optional[int] = None,
    offset: Optional[int] = None,
) -> List[OnboardingTask]:
    """Fetch all onboarding task templates, ordered by sort_order."""
    statement = select(OnboardingTask).order_by(OnboardingTask.sort_order)
    if offset is not None:
        statement = statement.offset(offset)
    if limit is not None:
        statement = statement.limit(limit)
    result = await session.execute(statement)
    return result.scalars().all()


async def get_onboarding_task_by_id(
    session: AsyncSession, task_id: uuid.UUID
) -> Optional[OnboardingTask]:
    """Fetch a single onboarding task template."""
    statement = select(OnboardingTask).where(OnboardingTask.id == task_id)
    result = await session.execute(statement)
    return result.scalar_one_or_none()


async def update_onboarding_task(
    session: AsyncSession, task_id: uuid.UUID, update_data: dict
) -> OnboardingTask:
    """Update an onboarding task template."""
    task = await get_onboarding_task_by_id(session, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task template not found")
    for key, value in update_data.items():
        if value is not None:
            setattr(task, key, value)
    session.add(task)
    await session.flush()
    return task


async def delete_onboarding_task(
    session: AsyncSession, task_id: uuid.UUID
) -> bool:
    """Delete an onboarding task template."""
    task = await get_onboarding_task_by_id(session, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task template not found")
    await session.delete(task)
    return True


async def assign_all_tasks_to_user(
    session: AsyncSession, user_id: uuid.UUID
) -> List[UserTask]:
    """
    Assign all mandatory onboarding tasks to a new student.
    Called after user creation during auth flow.
    """
    tasks = await get_all_onboarding_tasks(session)
    user_tasks = []
    for task in tasks:
        if task.is_mandatory:
            user_task = UserTask(
                user_id=user_id,
                task_id=task.id,
                status=TaskStatus.PENDING,
            )
            session.add(user_task)
            user_tasks.append(user_task)
    await session.flush()
    return user_tasks


async def get_user_tasks(
    session: AsyncSession, user_id: uuid.UUID
) -> List[UserTask]:
    """Fetch all tasks assigned to a specific student, with task details."""
    statement = (
        select(UserTask)
        .where(UserTask.user_id == user_id)
        .options(selectinload(UserTask.task))
        .order_by(UserTask.created_at)
    )
    result = await session.execute(statement)
    return result.scalars().all()


async def update_user_task(
    session: AsyncSession,
    user_task_id: uuid.UUID,
    user_id: uuid.UUID,
    update_data: dict,
) -> UserTask:
    """Update a student's task status."""
    statement = select(UserTask).where(
        UserTask.id == user_task_id,
        UserTask.user_id == user_id,
    )
    result = await session.execute(statement)
    user_task = result.scalar_one_or_none()

    if not user_task:
        raise HTTPException(status_code=404, detail="User task not found")

    for key, value in update_data.items():
        if value is not None:
            setattr(user_task, key, value)

    # Auto-set completed_at when status changes to completed
    if update_data.get("status") == TaskStatus.COMPLETED:
        user_task.completed_at = datetime.utcnow()

    user_task.updated_at = datetime.utcnow()
    session.add(user_task)
    await session.flush()
    return user_task


async def get_onboarding_progress(
    session: AsyncSession, user_id: uuid.UUID
) -> dict:
    """
    Calculate a student's overall onboarding progress.
    Returns completion stats for the dashboard.
    """
    user_tasks = await get_user_tasks(session, user_id)
    total = len(user_tasks)
    if total == 0:
        return {"total": 0, "completed": 0, "pending": 0, "percentage": 0}

    completed = sum(1 for t in user_tasks if t.status == TaskStatus.COMPLETED)
    pending = sum(1 for t in user_tasks if t.status == TaskStatus.PENDING)
    overdue = sum(1 for t in user_tasks if t.status == TaskStatus.OVERDUE)

    return {
        "total": total,
        "completed": completed,
        "pending": pending,
        "overdue": overdue,
        "in_progress": total - completed - pending - overdue,
        "percentage": round((completed / total) * 100, 1),
    }


async def auto_update_user_tasks(session: AsyncSession, user_id: uuid.UUID) -> dict:
    """
    Scan user's documents, status, and deadlines to auto-complete onboarding tasks
    and mark past-deadline tasks as OVERDUE (W6-06).
    """
    # 1. Fetch user tasks with templates
    user_tasks = await get_user_tasks(session, user_id)
    if not user_tasks:
        return {"completed": 0, "overdue": 0}

    # 2. Fetch user's documents
    from app.models.document import Document, DocumentStatus
    doc_statement = select(Document).where(Document.user_id == user_id)
    doc_result = await session.execute(doc_statement)
    documents = doc_result.scalars().all()

    # Check uploaded/verified/extraction_completed document types
    uploaded_types = {
        d.document_type for d in documents
        if d.status in (DocumentStatus.UPLOADED, DocumentStatus.VERIFIED, DocumentStatus.EXTRACTION_COMPLETED)
    }

    # 3. Fetch user details for checking fees and stages
    from app.models.user import User, AdmissionStatus
    user_statement = select(User).where(User.id == user_id)
    user_result = await session.execute(user_statement)
    user = user_result.scalar_one_or_none()

    now = datetime.utcnow()
    completed_count = 0
    overdue_count = 0
    has_updates = False

    # Map task titles to completion check functions/conditions
    for ut in user_tasks:
        if ut.status == TaskStatus.COMPLETED or not ut.task:
            continue

        title = ut.task.title
        should_complete = False

        # --- Document Task Criteria ---
        if title == "Upload 10th Marksheet" and "ssc_marksheet" in uploaded_types:
            should_complete = True
        elif title == "Upload 12th Marksheet" and "hsc_marksheet" in uploaded_types:
            should_complete = True
        elif title == "Upload Entrance Exam Scorecard" and any(t in uploaded_types for t in ("jee_scorecard", "mht_cet_scorecard")):
            should_complete = True
        elif title == "Upload Aadhaar Card" and "aadhaar" in uploaded_types:
            should_complete = True
        elif title == "Upload Passport-Size Photo" and "photograph" in uploaded_types:
            should_complete = True
        elif title == "Upload Caste Certificate" and any(t in uploaded_types for t in ("caste_certificate", "ews_certificate")):
            should_complete = True

        # --- Fee / Stage Criteria ---
        elif user:
            if title == "Pay Admission Fee" and user.admission_status == AdmissionStatus.ENROLLED:
                should_complete = True
            elif title == "Setup College Email & LMS Account" and user.admission_status == AdmissionStatus.ENROLLED:
                should_complete = True

        if should_complete:
            ut.status = TaskStatus.COMPLETED
            ut.completed_at = ut.completed_at or now
            ut.updated_at = now
            session.add(ut)
            has_updates = True
            completed_count += 1
        elif ut.task.deadline and ut.task.deadline < now and ut.status != TaskStatus.OVERDUE:
            ut.status = TaskStatus.OVERDUE
            ut.updated_at = now
            session.add(ut)
            has_updates = True
            overdue_count += 1

    if has_updates:
        await session.flush()

    return {"completed": completed_count, "overdue": overdue_count}


async def sweep_all_user_tasks(session: AsyncSession) -> dict:
    """
    Periodic background job: scans all students with active tasks,
    auto-completes matching tasks, and transitions past-deadline tasks to OVERDUE (W6-06).
    """
    stmt = (
        select(UserTask.user_id)
        .where(UserTask.status.in_([TaskStatus.PENDING, TaskStatus.IN_PROGRESS, TaskStatus.OVERDUE]))
        .distinct()
    )
    result = await session.execute(stmt)
    user_ids = result.scalars().all()

    total_completed = 0
    total_overdue = 0

    for uid in user_ids:
        res = await auto_update_user_tasks(session, uid)
        total_completed += res.get("completed", 0)
        total_overdue += res.get("overdue", 0)

    if total_completed > 0 or total_overdue > 0:
        await session.commit()

    return {
        "scanned_users": len(user_ids),
        "completed": total_completed,
        "overdue": total_overdue,
    }
