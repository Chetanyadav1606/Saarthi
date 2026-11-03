import uuid
from datetime import datetime, timedelta
import pytest
from httpx import AsyncClient, ASGITransport
from sqlmodel import select

from app.database import async_session
from app.main import app
from app.models.document import Document, DocumentStatus
from app.models.task import OnboardingTask, TaskCategory, TaskStatus, UserTask
from app.models.user import User, UserRole
from app.services.auth.auth_service import create_access_token
from app.services.core.task_service import (
    sweep_all_user_tasks,
)


import pytest_asyncio


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def _auth_headers(user: User) -> dict:
    role_val = user.role.value if hasattr(user.role, "value") else str(user.role)
    token = create_access_token(user.id, role_val)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_get_my_tasks_is_strictly_read_only(client: AsyncClient):
    """GET /tasks/my-tasks must be read-only and must not mutate UserTask rows (D-F3)."""
    uid_str = uuid.uuid4().hex[:8]
    async with async_session() as session:
        # Create student with pending task and uploaded doc that WOULD auto-complete if GET mutated
        student = User(
            email=f"task_ro_{uid_str}@example.com",
            full_name="Task RO Student",
            google_id=f"gid_{uid_str}",
            role=UserRole.STUDENT,
            password_hash="test",
        )
        task_tmpl = OnboardingTask(
            title="Upload 10th Marksheet",
            category=TaskCategory.DOCUMENT,
            is_mandatory=True,
        )
        session.add(student)
        session.add(task_tmpl)
        await session.flush()

        user_task = UserTask(
            user_id=student.id,
            task_id=task_tmpl.id,
            status=TaskStatus.PENDING,
        )
        doc = Document(
            user_id=student.id,
            document_type="ssc_marksheet",
            filename="10th.pdf",
            original_filename="10th.pdf",
            file_path="uploads/10th.pdf",
            file_type="application/pdf",
            file_size_bytes=1000,
            status=DocumentStatus.UPLOADED,
        )
        session.add(user_task)
        session.add(doc)
        await session.commit()
        await session.refresh(user_task)

    # Call GET /tasks/my-tasks
    resp = await client.get("/api/v1/tasks/my-tasks", headers=_auth_headers(student))
    assert resp.status_code == 200, resp.text
    tasks_data = resp.json()
    assert len(tasks_data) >= 1

    # Verify database state was NOT mutated by the GET request
    async with async_session() as session:
        stmt = select(UserTask).where(UserTask.id == user_task.id)
        current_ut = (await session.execute(stmt)).scalar_one()
        assert current_ut.status == TaskStatus.PENDING
        assert current_ut.completed_at is None


@pytest.mark.asyncio
async def test_task_sweep_marks_overdue_and_completed():
    """Periodic task sweep completes matching tasks and marks past-deadline tasks OVERDUE (D-F4, D-F5)."""
    uid_str = uuid.uuid4().hex[:8]
    async with async_session() as session:
        student = User(
            email=f"sweep_{uid_str}@example.com",
            full_name="Sweep Student",
            google_id=f"gid_{uid_str}",
            role=UserRole.STUDENT,
            password_hash="test",
        )
        # Task 1: Document uploaded -> Should complete
        tmpl1 = OnboardingTask(
            title="Upload 12th Marksheet",
            category=TaskCategory.DOCUMENT,
            is_mandatory=True,
        )
        # Task 2: Past deadline -> Should become OVERDUE
        tmpl2 = OnboardingTask(
            title="General Orientation Task",
            category=TaskCategory.ORIENTATION,
            deadline=datetime.utcnow() - timedelta(days=2),
            is_mandatory=True,
        )
        session.add_all([student, tmpl1, tmpl2])
        await session.flush()

        ut1 = UserTask(user_id=student.id, task_id=tmpl1.id, status=TaskStatus.PENDING)
        ut2 = UserTask(user_id=student.id, task_id=tmpl2.id, status=TaskStatus.PENDING)
        doc1 = Document(
            user_id=student.id,
            document_type="hsc_marksheet",
            filename="12th.pdf",
            original_filename="12th.pdf",
            file_path="uploads/12th.pdf",
            file_type="application/pdf",
            file_size_bytes=1000,
            status=DocumentStatus.VERIFIED,
        )
        session.add_all([ut1, ut2, doc1])
        await session.commit()

        # Run sweep
        sweep_res = await sweep_all_user_tasks(session)
        assert sweep_res["completed"] >= 1
        assert sweep_res["overdue"] >= 1

        # Check DB states
        stmt1 = select(UserTask).where(UserTask.id == ut1.id)
        res1 = (await session.execute(stmt1)).scalar_one()
        assert res1.status == TaskStatus.COMPLETED
        assert res1.completed_at is not None

        stmt2 = select(UserTask).where(UserTask.id == ut2.id)
        res2 = (await session.execute(stmt2)).scalar_one()
        assert res2.status == TaskStatus.OVERDUE


@pytest.mark.asyncio
async def test_mentor_read_only_student_tasks(client: AsyncClient):
    """Mentor can view assigned student's task list (A-32, E-Q1)."""
    m_str = uuid.uuid4().hex[:8]
    om_str = uuid.uuid4().hex[:8]
    s_str = uuid.uuid4().hex[:8]
    async with async_session() as session:
        mentor = User(
            email=f"mentor_{m_str}@example.com",
            full_name="Mentor Test",
            google_id=f"gid_{m_str}",
            role=UserRole.MENTOR,
            password_hash="test",
        )
        unassigned_mentor = User(
            email=f"other_mentor_{om_str}@example.com",
            full_name="Other Mentor",
            google_id=f"gid_{om_str}",
            role=UserRole.MENTOR,
            password_hash="test",
        )
        session.add_all([mentor, unassigned_mentor])
        await session.flush()

        student = User(
            email=f"assigned_std_{s_str}@example.com",
            full_name="Assigned Student",
            google_id=f"gid_{s_str}",
            role=UserRole.STUDENT,
            mentor_id=mentor.id,
            password_hash="test",
        )
        tmpl = OnboardingTask(
            title="Upload Aadhaar Card",
            category=TaskCategory.DOCUMENT,
        )
        session.add_all([student, tmpl])
        await session.flush()

        ut = UserTask(user_id=student.id, task_id=tmpl.id, status=TaskStatus.PENDING)
        session.add(ut)
        await session.commit()

    # Assigned mentor can read
    resp = await client.get(
        f"/api/v1/mentor/students/{student.id}/tasks",
        headers=_auth_headers(mentor),
    )
    assert resp.status_code == 200, resp.text
    tasks = resp.json()
    assert len(tasks) == 1
    assert tasks[0]["task"]["title"] == "Upload Aadhaar Card"
    assert tasks[0]["status"] == "pending"

    # Unassigned mentor receives 404 (assigned check fails)
    unauth_resp = await client.get(
        f"/api/v1/mentor/students/{student.id}/tasks",
        headers=_auth_headers(unassigned_mentor),
    )
    assert unauth_resp.status_code == 404
