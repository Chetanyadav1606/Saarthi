"""W6-03: Re-upload targets selected documents; set REJECTED + reason; write structured verification_errors."""

import json
import uuid
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlmodel import select

from app.main import app
from app.database import async_session
from app.models.user import User, UserRole, AdmissionStatus, OnboardingStage
from app.models.admission_application import AdmissionApplication
from app.models.document import Document, DocumentStatus
from app.models.audit_log import AuditLog
from app.models.notification import Notification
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
                email="admin-w603@saarthi.dev",
                full_name="Admin W603",
                google_id="admin-w603-gid",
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
                # Clean up notifications
                notifs = (await session.execute(select(Notification).where(Notification.recipient_id == uid))).scalars().all()
                for n in notifs:
                    await session.delete(n)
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
                # Clean up user
                u = await session.get(User, uid)
                if u:
                    await session.delete(u)
            await session.commit()


@pytest.mark.asyncio
async def test_reupload_targets_selected_document_only(admin_auth, cleanup_users):
    """Admin re-upload should only reject specified document(s) with structured verification_errors."""
    async with async_session() as session:
        student = User(
            email=f"target-doc-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Target Doc Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.DOCUMENTS_VERIFIED,
            stage=OnboardingStage.FEE_PAYMENT,
        )
        session.add(student)
        await session.flush()
        cleanup_users.append(student.id)

        app_record = AdmissionApplication(
            user_id=student.id,
            program_choice="Computer Engineering",
            full_name=student.full_name,
            email=student.email,
        )
        session.add(app_record)

        # doc1 is verified
        doc1 = Document(
            user_id=student.id,
            filename="ssc_marksheet.pdf",
            original_filename="ssc_marksheet.pdf",
            file_path="tests/ssc.pdf",
            file_type="application/pdf",
            document_type="ssc_marksheet",
            status=DocumentStatus.VERIFIED,
        )
        # doc2 needs re-upload
        doc2 = Document(
            user_id=student.id,
            filename="aadhaar.pdf",
            original_filename="aadhaar.pdf",
            file_path="tests/aadhaar.pdf",
            file_type="application/pdf",
            document_type="aadhaar",
            status=DocumentStatus.EXTRACTION_COMPLETED,
        )
        # doc3 is verified
        doc3 = Document(
            user_id=student.id,
            filename="hsc_marksheet.pdf",
            original_filename="hsc_marksheet.pdf",
            file_path="tests/hsc.pdf",
            file_type="application/pdf",
            document_type="hsc_marksheet",
            status=DocumentStatus.VERIFIED,
        )
        session.add(doc1)
        session.add(doc2)
        session.add(doc3)
        await session.commit()
        await session.refresh(doc1)
        await session.refresh(doc2)
        await session.refresh(doc3)

    payload = {
        "document_ids": [str(doc2.id)],
        "reason": "Aadhaar back side missing / blurry",
        "errors": {"side": "back_missing", "clarity": "low"},
    }

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{student.id}/request-reupload",
            headers=admin_auth["headers"],
            json=payload,
        )
        assert res.status_code == 200
        data = res.json()
        assert data["message"] == "Re-upload requested"
        assert str(doc2.id) in [str(d) for d in data.get("targeted_document_ids", [])]

    # Verify database state
    async with async_session() as session:
        d1 = await session.get(Document, doc1.id)
        d2 = await session.get(Document, doc2.id)
        d3 = await session.get(Document, doc3.id)
        u = await session.get(User, student.id)

        # doc1 and doc3 MUST stay VERIFIED (no whole-account reset!)
        assert d1.status == DocumentStatus.VERIFIED
        assert d3.status == DocumentStatus.VERIFIED

        # doc2 MUST be REJECTED with reason and structured verification_errors
        assert d2.status == DocumentStatus.REJECTED
        assert d2.rejection_reason == "Aadhaar back side missing / blurry"
        assert d2.verification_errors is not None
        assert d2.verification_errors["reason"] == "Aadhaar back side missing / blurry"
        assert d2.verification_errors["errors"]["side"] == "back_missing"

        # Student status is DOCUMENTS_UPLOADED (not NOT_APPLIED)
        assert u.admission_status == AdmissionStatus.DOCUMENTS_UPLOADED
        assert u.stage == OnboardingStage.DOCUMENTS

        # Audit log written
        audit = (
            await session.execute(
                select(AuditLog)
                .where(AuditLog.resource_id == str(student.id))
                .order_by(AuditLog.created_at.desc())
            )
        ).scalars().first()
        assert audit is not None
        assert audit.action == "application.reupload_requested"
        details = json.loads(audit.details) if isinstance(audit.details, str) else audit.details
        assert str(doc2.id) in details.get("document_ids", [])


@pytest.mark.asyncio
async def test_reupload_document_of_another_user_returns_400(admin_auth, cleanup_users):
    """Passing a document ID that does not belong to the student returns 400."""
    async with async_session() as session:
        student1 = User(
            email=f"s1-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Student 1",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
        )
        student2 = User(
            email=f"s2-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Student 2",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
        )
        session.add(student1)
        session.add(student2)
        await session.flush()
        cleanup_users.extend([student1.id, student2.id])

        doc_s2 = Document(
            user_id=student2.id,
            filename="s2.pdf",
            original_filename="s2.pdf",
            file_path="tests/s2.pdf",
            file_type="application/pdf",
            status=DocumentStatus.UPLOADED,
        )
        session.add(doc_s2)
        await session.commit()
        await session.refresh(doc_s2)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{student1.id}/request-reupload",
            headers=admin_auth["headers"],
            json={"document_ids": [str(doc_s2.id)], "reason": "Bad doc"},
        )
        assert res.status_code == 400
        assert "not belong" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_reupload_enrolled_student_returns_409(admin_auth, cleanup_users):
    """Cannot request re-upload for already enrolled student."""
    async with async_session() as session:
        student = User(
            email=f"enr-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Enrolled Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.ENROLLED,
            stage=OnboardingStage.ORIENTATION,
        )
        session.add(student)
        await session.commit()
        cleanup_users.append(student.id)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{student.id}/request-reupload",
            headers=admin_auth["headers"],
            json={"reason": "Any reason"},
        )
        assert res.status_code == 409
        assert "enrolled" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_reupload_empty_body_targets_unverified_documents(admin_auth, cleanup_users):
    """When no document_ids specified, defaults to unverified documents and writes verification_errors."""
    async with async_session() as session:
        student = User(
            email=f"default-reup-{uuid.uuid4().hex[:8]}@saarthi.dev",
            full_name="Default Reup Student",
            google_id=f"gid-{uuid.uuid4().hex[:8]}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.DOCUMENTS_UPLOADED,
            stage=OnboardingStage.DOCUMENTS,
        )
        session.add(student)
        await session.flush()
        cleanup_users.append(student.id)

        doc1 = Document(
            user_id=student.id,
            filename="doc1.pdf",
            original_filename="doc1.pdf",
            file_path="tests/doc1.pdf",
            file_type="application/pdf",
            status=DocumentStatus.VERIFIED,
        )
        doc2 = Document(
            user_id=student.id,
            filename="doc2.pdf",
            original_filename="doc2.pdf",
            file_path="tests/doc2.pdf",
            file_type="application/pdf",
            status=DocumentStatus.UPLOADED,
        )
        session.add(doc1)
        session.add(doc2)
        await session.commit()
        await session.refresh(doc1)
        await session.refresh(doc2)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            f"/api/v1/admin/applications/{student.id}/request-reupload",
            headers=admin_auth["headers"],
            json={},
        )
        assert res.status_code == 200
        data = res.json()
        assert str(doc2.id) in [str(d) for d in data.get("targeted_document_ids", [])]

    async with async_session() as session:
        d1 = await session.get(Document, doc1.id)
        d2 = await session.get(Document, doc2.id)
        assert d1.status == DocumentStatus.VERIFIED
        assert d2.status == DocumentStatus.REJECTED
        assert d2.verification_errors is not None
