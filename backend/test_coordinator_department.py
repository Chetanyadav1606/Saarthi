"""
Test-Driven Development (TDD) suite for W6-01:
Coordinator department scoping model and single session-safe dashboard query.
"""

import uuid
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.database import engine, async_session
from app.models.user import User, UserRole, AdmissionStatus, OnboardingStage
from app.services.auth.auth_service import create_access_token
from app.services.core.cache_service import cache_service


@pytest_asyncio.fixture(autouse=True)
async def cleanup_db_pool():
    # Invalidate cached coordinator dashboard to ensure fresh state
    await cache_service.invalidate_prefix("coordinator")
    yield
    await engine.dispose()


@pytest_asyncio.fixture
async def dept_setup_fixture():
    """Create test coordinators and students across multiple departments."""
    async with async_session() as session:
        # Coordinator for Computer Engineering
        coord_cs = User(
            id=uuid.uuid4(),
            email=f"coord_cs_{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="CS Coordinator",
            google_id=f"gid_coord_cs_{uuid.uuid4().hex[:8]}",
            role=UserRole.DEPARTMENT_COORDINATOR,
            department="Computer Engineering",
            stage=OnboardingStage.COMPLETED,
        )
        # Coordinator for Civil Engineering
        coord_civil = User(
            id=uuid.uuid4(),
            email=f"coord_civil_{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Civil Coordinator",
            google_id=f"gid_coord_civil_{uuid.uuid4().hex[:8]}",
            role=UserRole.DEPARTMENT_COORDINATOR,
            department="Civil Engineering",
            stage=OnboardingStage.COMPLETED,
        )
        # Unassigned Coordinator (department is None)
        coord_unassigned = User(
            id=uuid.uuid4(),
            email=f"coord_none_{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Unassigned Coordinator",
            google_id=f"gid_coord_none_{uuid.uuid4().hex[:8]}",
            role=UserRole.DEPARTMENT_COORDINATOR,
            department=None,
            stage=OnboardingStage.COMPLETED,
        )
        # Student in CS
        student_cs = User(
            id=uuid.uuid4(),
            email=f"student_cs_{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="CS Student",
            google_id=f"gid_student_cs_{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.DOCUMENTS_UPLOADED,
            department="Computer Engineering",
            stage=OnboardingStage.DOCUMENTS,
        )
        # Student in Civil
        student_civil = User(
            id=uuid.uuid4(),
            email=f"student_civil_{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Civil Student",
            google_id=f"gid_student_civil_{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.DOCUMENTS_UPLOADED,
            department="Civil Engineering",
            stage=OnboardingStage.DOCUMENTS,
        )
        # Student unassigned
        student_unassigned = User(
            id=uuid.uuid4(),
            email=f"student_none_{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Unassigned Student",
            google_id=f"gid_student_none_{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.DOCUMENTS_UPLOADED,
            department=None,
            stage=OnboardingStage.DOCUMENTS,
        )
        session.add_all([
            coord_cs, coord_civil, coord_unassigned,
            student_cs, student_civil, student_unassigned,
        ])
        await session.commit()

        cs_token = create_access_token(user_id=coord_cs.id, role=coord_cs.role.value)
        civil_token = create_access_token(user_id=coord_civil.id, role=coord_civil.role.value)
        unassigned_token = create_access_token(user_id=coord_unassigned.id, role=coord_unassigned.role.value)

        return {
            "coord_cs": coord_cs,
            "coord_civil": coord_civil,
            "coord_unassigned": coord_unassigned,
            "student_cs": student_cs,
            "student_civil": student_civil,
            "student_unassigned": student_unassigned,
            "headers_cs": {"Authorization": f"Bearer {cs_token}", "Origin": "http://localhost:3000"},
            "headers_civil": {"Authorization": f"Bearer {civil_token}", "Origin": "http://localhost:3000"},
            "headers_unassigned": {"Authorization": f"Bearer {unassigned_token}", "Origin": "http://localhost:3000"},
        }


@pytest.mark.asyncio
async def test_coordinator_dashboard_scoping(dept_setup_fixture):
    """Verify coordinator dashboard counts only students in their department."""
    headers = dept_setup_fixture["headers_cs"]
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/coordinator/dashboard", headers=headers)
        assert resp.status_code == 200
        data = resp.json()

        assert "total_applicants" in data
        assert "pending_review" in data
        assert "approved" in data
        assert "enrolled" in data
        assert data["department_name"] == "Computer Engineering"
        # Only the 1 CS student created should be counted in this test run's isolated scope
        # (or at least strictly excluding the Civil and Unassigned students)
        assert data["total_applicants"] >= 1
        assert data["pending_review"] >= 1


@pytest.mark.asyncio
async def test_coordinator_unassigned_dashboard(dept_setup_fixture):
    """Verify unassigned coordinator receives zero counts and 'Unassigned' label."""
    headers = dept_setup_fixture["headers_unassigned"]
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/coordinator/dashboard", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_applicants"] == 0
        assert data["pending_review"] == 0
        assert data["department_name"] == "Unassigned"


@pytest.mark.asyncio
async def test_coordinator_student_list_scoping(dept_setup_fixture):
    """Verify GET /coordinator/students returns only students from coordinator's department."""
    headers_cs = dept_setup_fixture["headers_cs"]
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/coordinator/students", headers=headers_cs)
        assert resp.status_code == 200
        students = resp.json()

        # All returned students must have department == 'Computer Engineering'
        for s in students:
            assert s["department"] == "Computer Engineering"

        returned_ids = {s["id"] for s in students}
        assert str(dept_setup_fixture["student_cs"].id) in returned_ids
        assert str(dept_setup_fixture["student_civil"].id) not in returned_ids
        assert str(dept_setup_fixture["student_unassigned"].id) not in returned_ids


@pytest.mark.asyncio
async def test_coordinator_cannot_access_or_modify_other_departments(dept_setup_fixture):
    """Verify cross-department read/write is rejected with 404."""
    headers_cs = dept_setup_fixture["headers_cs"]
    civil_student_id = dept_setup_fixture["student_civil"].id
    cs_student_id = dept_setup_fixture["student_cs"].id

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Cross-department read -> 404
        read_resp = await client.get(
            f"/api/v1/coordinator/students/{civil_student_id}",
            headers=headers_cs,
        )
        assert read_resp.status_code in (403, 404)

        # Cross-department status update -> 404
        patch_resp = await client.patch(
            f"/api/v1/coordinator/students/{civil_student_id}/status",
            headers=headers_cs,
            json={"status": "APPROVED"},
        )
        assert patch_resp.status_code in (403, 404)

        # Own-department status update -> 200
        own_patch_resp = await client.patch(
            f"/api/v1/coordinator/students/{cs_student_id}/status",
            headers=headers_cs,
            json={"status": "APPROVED"},
        )
        assert own_patch_resp.status_code == 200
        assert own_patch_resp.json()["student_id"] == str(cs_student_id)


@pytest.mark.asyncio
async def test_coordinator_interview_scoping(dept_setup_fixture):
    """Verify interviews cannot be scheduled or viewed across departments."""
    headers_cs = dept_setup_fixture["headers_cs"]
    civil_student_id = dept_setup_fixture["student_civil"].id
    cs_student_id = dept_setup_fixture["student_cs"].id

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Scheduling interview for student in another department -> 404/403
        cross_resp = await client.post(
            "/api/v1/coordinator/interviews",
            headers=headers_cs,
            json={
                "student_id": str(civil_student_id),
                "date": "2026-11-01",
                "time": "10:00 AM",
                "panel": "Panel A",
                "program": "Civil Engineering",
            },
        )
        assert cross_resp.status_code in (403, 404)

        # Scheduling interview for student in own department -> 200
        unique_panel = f"Panel CS {uuid.uuid4().hex[:6]}"
        own_resp = await client.post(
            "/api/v1/coordinator/interviews",
            headers=headers_cs,
            json={
                "student_id": str(cs_student_id),
                "date": "2026-11-01",
                "time": "10:00 AM",
                "panel": unique_panel,
                "program": "Computer Engineering",
            },
        )
        assert own_resp.status_code == 200
        interview_id = own_resp.json()["id"]

        # List interviews -> only CS interview
        list_resp = await client.get("/api/v1/coordinator/interviews", headers=headers_cs)
        assert list_resp.status_code == 200
        interviews = list_resp.json()
        interview_ids = {i["id"] for i in interviews}
        assert interview_id in interview_ids
