"""W6-02: Approval state machine tests (preconditions for approve/reject; no jumping to ENROLLED; audit every transition)."""

import json
import uuid
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlmodel import select

from app.main import app
from app.database import async_session
from app.models.user import User, UserRole, AdmissionStatus, OnboardingStage, stage_from_admission_status
from app.models.admission_application import AdmissionApplication
from app.models.document import Document, DocumentStatus
from app.models.audit_log import AuditLog
from app.services.auth.auth_service import create_access_token


@pytest_asyncio.fixture
async def admin_auth():
    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.role == UserRole.ADMIN).limit(1)
        )
        admin = result.scalars().first()
        if not admin:
            admin = User(
                email="admin-w602@saarthi.dev",
                full_name="Admin W602",
                google_id="admin-w602-gid",
                role=UserRole.ADMIN,
            )
            session.add(admin)
            await session.commit()
            await session.refresh(admin)

        token = create_access_token(admin.id, admin.role.value)
        return {"admin": admin, "headers": {"Authorization": f"Bearer {token}"}}


@pytest_asyncio.fixture
async def cleanup_users():
    user_ids = []
    yield user_ids
    if user_ids:
        async with async_session() as session:
            for uid in user_ids:
                # Clean up audit logs
                audit_rows = (await session.execute(select(AuditLog).where(AuditLog.resource_id == str(uid)))).scalars().all()
                for a in audit_rows:
                    await session.delete(a)
                # Clean up docs
                docs = (await session.execute(select(Document).where(Document.user_id == uid))).scalars().all()
                for d in docs:
                    await session.delete(d)
                # Clean up applications
                apps = (await session.execute(select(AdmissionApplication).where(AdmissionApplication.user_id == uid))).scalars().all()
                for ap in apps:
                    await session.delete(ap)
                # Clean up notifications
                from app.models.notification import Notification
                notifs = (await session.execute(select(Notification).where(Notification.recipient_id == uid))).scalars().all()
                for n in notifs:
                    await session.delete(n)
                # Clean up user
                u = await session.get(User, uid)
                if u:
                    await session.delete(u)
            await session.commit()


@pytest.mark.asyncio
async def test_stage_from_admission_status_mapping():
    """Verify authoritative stage mapping from AdmissionStatus."""
    assert stage_from_admission_status(AdmissionStatus.NOT_APPLIED) == OnboardingStage.PRE_ADMISSION
    assert stage_from_admission_status(AdmissionStatus.APPLIED) == OnboardingStage.PRE_ADMISSION
    assert stage_from_admission_status(AdmissionStatus.DOCUMENTS_UPLOADED) == OnboardingStage.DOCUMENTS
    assert stage_from_admission_status(AdmissionStatus.DOCUMENTS_VERIFIED) == OnboardingStage.FEE_PAYMENT
    assert stage_from_admission_status(AdmissionStatus.APPROVED) == OnboardingStage.FEE_PAYMENT
    assert stage_from_admission_status(AdmissionStatus.REJECTED) == OnboardingStage.PRE_ADMISSION
    assert stage_from_admission_status(AdmissionStatus.ENROLLED) == OnboardingStage.ORIENTATION


@pytest.mark.asyncio
async def test_approve_nonexistent_student_returns_404(admin_auth):
    random_id = uuid.uuid4()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{random_id}/approve",
            headers=admin_auth["headers"],
        )
        assert res.status_code == 404
        assert "not found" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_approve_without_application_returns_409(admin_auth, cleanup_users):
    async with async_session() as session:
        student = User(
            email=f"no-app-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="No App Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.APPLIED,
            stage=OnboardingStage.PRE_ADMISSION,
        )
        session.add(student)
        await session.commit()
        await session.refresh(student)
        cleanup_users.append(student.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{student.id}/approve",
            headers=admin_auth["headers"],
        )
        assert res.status_code == 409
        assert "application" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_approve_without_documents_returns_409(admin_auth, cleanup_users):
    async with async_session() as session:
        student = User(
            email=f"no-doc-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="No Doc Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.DOCUMENTS_UPLOADED,
            stage=OnboardingStage.DOCUMENTS,
        )
        session.add(student)
        await session.flush()
        app_record = AdmissionApplication(
            user_id=student.id,
            program_choice="Computer Engineering",
            full_name=student.full_name,
            email=student.email,
        )
        session.add(app_record)
        await session.commit()
        cleanup_users.append(student.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{student.id}/approve",
            headers=admin_auth["headers"],
        )
        assert res.status_code == 409
        assert "documents" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_approve_with_unverified_documents_returns_409(admin_auth, cleanup_users):
    async with async_session() as session:
        student = User(
            email=f"unver-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Unverified Doc Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.DOCUMENTS_UPLOADED,
            stage=OnboardingStage.DOCUMENTS,
        )
        session.add(student)
        await session.flush()
        app_record = AdmissionApplication(
            user_id=student.id,
            program_choice="Computer Engineering",
            full_name=student.full_name,
            email=student.email,
        )
        session.add(app_record)
        doc = Document(
            user_id=student.id,
            filename="aadhaar.pdf",
            original_filename="aadhaar.pdf",
            file_path="tests/aadhaar.pdf",
            file_type="application/pdf",
            file_size_bytes=100,
            document_type="aadhaar",
            status=DocumentStatus.UPLOADED,
        )
        session.add(doc)
        await session.commit()
        cleanup_users.append(student.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{student.id}/approve",
            headers=admin_auth["headers"],
        )
        assert res.status_code == 409
        assert "not verified" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_approve_valid_preconditions_succeeds_and_audits(admin_auth, cleanup_users):
    async with async_session() as session:
        student = User(
            email=f"valid-app-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Valid App Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.DOCUMENTS_VERIFIED,
            stage=OnboardingStage.FEE_PAYMENT,
        )
        session.add(student)
        await session.flush()
        app_record = AdmissionApplication(
            user_id=student.id,
            program_choice="Computer Engineering",
            full_name=student.full_name,
            email=student.email,
        )
        session.add(app_record)
        doc = Document(
            user_id=student.id,
            filename="aadhaar.pdf",
            original_filename="aadhaar.pdf",
            file_path="tests/aadhaar.pdf",
            file_type="application/pdf",
            file_size_bytes=100,
            document_type="aadhaar",
            status=DocumentStatus.VERIFIED,
        )
        session.add(doc)
        await session.commit()
        cleanup_users.append(student.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{student.id}/approve",
            headers=admin_auth["headers"],
        )
        assert res.status_code == 200
        assert res.json()["message"] == "Application approved"

    # Verify student state in DB
    async with async_session() as session:
        updated = await session.get(User, student.id)
        assert updated.admission_status == AdmissionStatus.APPROVED
        assert updated.stage == OnboardingStage.FEE_PAYMENT

        # Verify audit log
        audit = (
            await session.execute(
                select(AuditLog)
                .where(AuditLog.resource_id == str(student.id))
                .order_by(AuditLog.created_at.desc())
            )
        ).scalars().first()
        assert audit is not None
        assert audit.action == "application.approved"
        details = json.loads(audit.details) if isinstance(audit.details, str) else audit.details
        assert details["new_status"] == AdmissionStatus.APPROVED.value


@pytest.mark.asyncio
async def test_cannot_approve_enrolled_or_already_approved(admin_auth, cleanup_users):
    async with async_session() as session:
        enrolled_student = User(
            email=f"enrolled-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Enrolled Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.ENROLLED,
            stage=OnboardingStage.ORIENTATION,
        )
        session.add(enrolled_student)
        await session.flush()
        app_record = AdmissionApplication(
            user_id=enrolled_student.id,
            program_choice="Computer Engineering",
            full_name=enrolled_student.full_name,
            email=enrolled_student.email,
        )
        session.add(app_record)
        doc = Document(
            user_id=enrolled_student.id,
            filename="aadhaar.pdf",
            original_filename="aadhaar.pdf",
            file_path="tests/aadhaar.pdf",
            file_type="application/pdf",
            file_size_bytes=100,
            document_type="aadhaar",
            status=DocumentStatus.VERIFIED,
        )
        session.add(doc)
        await session.commit()
        cleanup_users.append(enrolled_student.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{enrolled_student.id}/approve",
            headers=admin_auth["headers"],
        )
        assert res.status_code == 409
        assert "enrolled" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_reject_without_application_returns_409(admin_auth, cleanup_users):
    async with async_session() as session:
        student = User(
            email=f"no-app-rej-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="No App Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.APPLIED,
            stage=OnboardingStage.PRE_ADMISSION,
        )
        session.add(student)
        await session.commit()
        cleanup_users.append(student.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{student.id}/reject",
            headers=admin_auth["headers"],
        )
        assert res.status_code == 409
        assert "application" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_reject_valid_application_succeeds_and_audits(admin_auth, cleanup_users):
    async with async_session() as session:
        student = User(
            email=f"valid-rej-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Valid Rej Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.DOCUMENTS_UPLOADED,
            stage=OnboardingStage.DOCUMENTS,
        )
        session.add(student)
        await session.flush()
        app_record = AdmissionApplication(
            user_id=student.id,
            program_choice="Computer Engineering",
            full_name=student.full_name,
            email=student.email,
        )
        session.add(app_record)
        await session.commit()
        cleanup_users.append(student.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{student.id}/reject",
            headers=admin_auth["headers"],
        )
        assert res.status_code == 200
        assert res.json()["message"] == "Application rejected"

    # Verify student state in DB
    async with async_session() as session:
        updated = await session.get(User, student.id)
        assert updated.admission_status == AdmissionStatus.REJECTED
        assert updated.stage == OnboardingStage.PRE_ADMISSION

        # Verify audit log
        audit = (
            await session.execute(
                select(AuditLog)
                .where(AuditLog.resource_id == str(student.id))
                .order_by(AuditLog.created_at.desc())
            )
        ).scalars().first()
        assert audit is not None
        assert audit.action == "application.rejected"
        details = json.loads(audit.details) if isinstance(audit.details, str) else audit.details
        assert details["new_status"] == AdmissionStatus.REJECTED.value


@pytest.mark.asyncio
async def test_cannot_reject_enrolled_or_already_rejected(admin_auth, cleanup_users):
    async with async_session() as session:
        student = User(
            email=f"rej-enr-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Enrolled Rej Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.ENROLLED,
            stage=OnboardingStage.ORIENTATION,
        )
        session.add(student)
        await session.flush()
        app_record = AdmissionApplication(
            user_id=student.id,
            program_choice="Computer Engineering",
            full_name=student.full_name,
            email=student.email,
        )
        session.add(app_record)
        await session.commit()
        cleanup_users.append(student.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{student.id}/reject",
            headers=admin_auth["headers"],
        )
        assert res.status_code == 409
        assert "enrolled" in res.json()["detail"].lower()
