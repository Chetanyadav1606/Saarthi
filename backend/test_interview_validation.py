"""W6-04: Interview validation + notifications tests (date/time types, conflict check, notify student)."""

import uuid
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlmodel import select

from app.main import app
from app.database import async_session
from app.models.user import User, UserRole
from app.models.interview import Interview
from app.models.notification import Notification
from app.models.audit_log import AuditLog
from app.services.auth.auth_service import create_access_token


@pytest_asyncio.fixture
async def coordinator_auth():
    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.role == UserRole.DEPARTMENT_COORDINATOR).limit(1)
        )
        coord = result.scalars().first()
        if not coord:
            coord = User(
                email=f"coord-w604-{uuid.uuid4().hex[:6]}@saarthi.dev",
                full_name="Coordinator W604",
                google_id=f"coord-w604-gid-{uuid.uuid4().hex[:6]}",
                role=UserRole.DEPARTMENT_COORDINATOR,
                department="Computer Engineering",
            )
            session.add(coord)
            await session.commit()
            await session.refresh(coord)
        elif not coord.department:
            coord.department = "Computer Engineering"
            session.add(coord)
            await session.commit()

        token = create_access_token(coord.id, coord.role.value)
        return {"coordinator": coord, "headers": {"Authorization": f"Bearer {token}"}}


@pytest_asyncio.fixture
async def cleanup_entities():
    records = {"users": [], "interviews": []}
    yield records
    async with async_session() as session:
        for iid in records["interviews"]:
            iv = await session.get(Interview, iid)
            if iv:
                await session.delete(iv)
        for uid in records["users"]:
            # Clean up notifications
            notifs = (await session.execute(select(Notification).where(Notification.recipient_id == uid))).scalars().all()
            for n in notifs:
                await session.delete(n)
            # Clean up audit logs
            audits = (await session.execute(select(AuditLog).where(AuditLog.resource_id == str(uid)))).scalars().all()
            for a in audits:
                await session.delete(a)
            # Clean up interviews
            ivs = (await session.execute(select(Interview).where(Interview.student_id == uid))).scalars().all()
            for iv in ivs:
                await session.delete(iv)
            u = await session.get(User, uid)
            if u:
                await session.delete(u)
        await session.commit()


@pytest.mark.asyncio
async def test_invalid_date_format_returns_422(coordinator_auth, cleanup_entities):
    """Invalid date format or non-existent date (e.g. Feb 30) must return 422."""
    async with async_session() as session:
        student = User(
            email=f"s-date-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Date Test Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            department="Computer Engineering",
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)
        cleanup_entities["users"].append(student.id)

    # Test bad format
    payload = {
        "student_id": str(student.id),
        "date": "24-10-2026",  # Not YYYY-MM-DD
        "time": "10:00 AM",
        "panel": "Panel A",
        "program": "Computer Engineering",
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/coordinator/interviews",
            headers=coordinator_auth["headers"],
            json=payload,
        )
        assert res.status_code == 422

    # Test invalid calendar day
    payload["date"] = "2026-02-30"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/coordinator/interviews",
            headers=coordinator_auth["headers"],
            json=payload,
        )
        assert res.status_code == 422


@pytest.mark.asyncio
async def test_invalid_time_format_returns_422(coordinator_auth, cleanup_entities):
    """Invalid time format must return 422."""
    async with async_session() as session:
        student = User(
            email=f"s-time-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Time Test Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            department="Computer Engineering",
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)
        cleanup_entities["users"].append(student.id)

    payload = {
        "student_id": str(student.id),
        "date": "2026-11-15",
        "time": "99:99",
        "panel": "Panel A",
        "program": "Computer Engineering",
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/coordinator/interviews",
            headers=coordinator_auth["headers"],
            json=payload,
        )
        assert res.status_code == 422


@pytest.mark.asyncio
async def test_duplicate_student_slot_conflict_returns_409(coordinator_auth, cleanup_entities):
    """Scheduling the same student at the same date and time must return 409 conflict."""
    async with async_session() as session:
        student = User(
            email=f"s-conflict-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Conflict Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            department="Computer Engineering",
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)
        cleanup_entities["users"].append(student.id)

    payload1 = {
        "student_id": str(student.id),
        "date": "2026-11-20",
        "time": "10:00 AM",
        "panel": "Panel A",
        "program": "Computer Engineering",
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res1 = await client.post(
            "/api/v1/coordinator/interviews",
            headers=coordinator_auth["headers"],
            json=payload1,
        )
        assert res1.status_code == 200
        cleanup_entities["interviews"].append(uuid.UUID(res1.json()["id"]))

    # Attempt to schedule same student at same date & time with Panel B
    payload2 = {
        "student_id": str(student.id),
        "date": "2026-11-20",
        "time": "10:00 AM",
        "panel": "Panel B",
        "program": "Computer Engineering",
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res2 = await client.post(
            "/api/v1/coordinator/interviews",
            headers=coordinator_auth["headers"],
            json=payload2,
        )
        assert res2.status_code == 409
        assert "student already has an interview" in res2.json()["detail"].lower()


@pytest.mark.asyncio
async def test_duplicate_panel_slot_conflict_returns_409(coordinator_auth, cleanup_entities):
    """Scheduling two different students with the same panel at the same date and time must return 409 conflict."""
    async with async_session() as session:
        student1 = User(
            email=f"s1-panel-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Panel Student 1",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            department="Computer Engineering",
        )
        student2 = User(
            email=f"s2-panel-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Panel Student 2",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            department="Computer Engineering",
        )
        session.add(student1)
        session.add(student2)
        await session.commit()
        await session.refresh(student1)
        await session.refresh(student2)
        cleanup_entities["users"].extend([student1.id, student2.id])

    payload1 = {
        "student_id": str(student1.id),
        "date": "2026-11-21",
        "time": "02:00 PM",
        "panel": "Admissions Committee 1",
        "program": "Computer Engineering",
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res1 = await client.post(
            "/api/v1/coordinator/interviews",
            headers=coordinator_auth["headers"],
            json=payload1,
        )
        assert res1.status_code == 200
        cleanup_entities["interviews"].append(uuid.UUID(res1.json()["id"]))

    payload2 = {
        "student_id": str(student2.id),
        "date": "2026-11-21",
        "time": "02:00 PM",
        "panel": "Admissions Committee 1",
        "program": "Computer Engineering",
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res2 = await client.post(
            "/api/v1/coordinator/interviews",
            headers=coordinator_auth["headers"],
            json=payload2,
        )
        assert res2.status_code == 409
        assert "panel" in res2.json()["detail"].lower()


@pytest.mark.asyncio
async def test_valid_interview_scheduling_notifies_student(coordinator_auth, cleanup_entities):
    """Scheduling an interview creates a Notification row for the student."""
    async with async_session() as session:
        student = User(
            email=f"s-notice-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Notice Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            department="Computer Engineering",
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)
        cleanup_entities["users"].append(student.id)

    payload = {
        "student_id": str(student.id),
        "date": "2026-11-25",
        "time": "11:30 AM",
        "panel": "Panel Alpha",
        "program": "Computer Engineering",
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/coordinator/interviews",
            headers=coordinator_auth["headers"],
            json=payload,
        )
        assert res.status_code == 200
        interview_id = res.json()["id"]
        cleanup_entities["interviews"].append(uuid.UUID(interview_id))

    # Verify notification in DB
    async with async_session() as session:
        notif = (
            await session.execute(
                select(Notification)
                .where(Notification.recipient_id == student.id)
                .order_by(Notification.created_at.desc())
            )
        ).scalars().first()
        assert notif is not None
        assert "Interview Scheduled" in notif.title
        assert "Panel Alpha" in notif.body
        assert "11:30 AM" in notif.body


@pytest.mark.asyncio
async def test_interview_status_update_notifies_student(coordinator_auth, cleanup_entities):
    """Updating interview status notifies the student."""
    async with async_session() as session:
        student = User(
            email=f"s-stat-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Status Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            department="Computer Engineering",
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)
        cleanup_entities["users"].append(student.id)

        iv = Interview(
            student_id=student.id,
            date="2026-11-28",
            time="03:00 PM",
            panel="Panel Beta",
            program="Computer Engineering",
            status="scheduled",
        )
        session.add(iv)
        await session.commit()
        await session.refresh(iv)
        cleanup_entities["interviews"].append(iv.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.patch(
            f"/api/v1/coordinator/interviews/{iv.id}/status",
            headers=coordinator_auth["headers"],
            json={"status": "completed"},
        )
        assert res.status_code == 200

    # Verify status update notification in DB
    async with async_session() as session:
        notif = (
            await session.execute(
                select(Notification)
                .where(
                    Notification.recipient_id == student.id,
                    Notification.title.ilike("%completed%"),
                )
            )
        ).scalars().first()
        assert notif is not None
        assert "completed" in notif.body.lower()
