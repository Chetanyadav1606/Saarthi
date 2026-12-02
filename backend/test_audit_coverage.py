"""P0-12: audit coverage for staff mutations, exports, payments, knowledge and deletions."""

import json
import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, update, or_
from sqlmodel import select

from app.database import async_session, engine
from app.main import app
from app.models.admission_application import AdmissionApplication
from app.models.audit_log import AuditLog
from app.models.document import Document, DocumentStatus
from app.models.interview import Interview
from app.models.knowledge import KnowledgeCategory
from app.models.notification import Notification
from app.models.payment import FeePayment, Payment
from app.models.role import UserRoleLink
from app.models.task import UserTask
from app.models.user import AdmissionStatus, User, UserRole
from app.services import payment_service as payment_service_module
from app.services.auth.auth_service import create_access_token
from app.services.fees import fee_catalog
from app.services.payment_service import payment_service


def _account(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role.value,
        "token": create_access_token(user.id, user.role.value),
    }


def _auth(account: dict) -> dict:
    return {"Authorization": f"Bearer {account['token']}"}


@pytest.fixture(autouse=True)
def local_payment_switches(monkeypatch):
    """Offline test environment: test keys for signature generation."""
    monkeypatch.setattr(payment_service_module.settings, "APP_ENV", "development")
    monkeypatch.setattr(payment_service_module.settings, "RAZORPAY_TEST_MODE", True)
    monkeypatch.setattr(payment_service_module.settings, "PAYMENT_DEMO_MODE", False)
    monkeypatch.setattr(payment_service, "key_id", "rzp_test_p0_12")
    monkeypatch.setattr(payment_service, "key_secret", "secret_p0_12_audit")


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest_asyncio.fixture
async def accounts(tmp_path):
    source = tmp_path / "p0-12-source.pdf"
    source.write_text("P0-12 test document", encoding="utf-8")

    async with async_session() as session:
        admin = User(
            email=f"p0-12-admin-{uuid.uuid4().hex}@example.com",
            full_name="P0-12 Admin",
            google_id=f"p0-12-admin-{uuid.uuid4().hex}",
            role=UserRole.ADMIN,
        )
        coordinator = User(
            email=f"p0-12-coord-{uuid.uuid4().hex}@example.com",
            full_name="P0-12 Coordinator",
            google_id=f"p0-12-coord-{uuid.uuid4().hex}",
            role=UserRole.DEPARTMENT_COORDINATOR,
            department="Computer Science",
        )
        mentor = User(
            email=f"p0-12-mentor-{uuid.uuid4().hex}@example.com",
            full_name="P0-12 Mentor",
            google_id=f"p0-12-mentor-{uuid.uuid4().hex}",
            role=UserRole.MENTOR,
        )
        student = User(
            email=f"p0-12-student-{uuid.uuid4().hex}@example.com",
            full_name="P0-12 Student",
            google_id=f"p0-12-student-{uuid.uuid4().hex}",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.DOCUMENTS_UPLOADED,
            department="Computer Science",
        )
        session.add(admin)
        session.add(coordinator)
        session.add(mentor)
        session.add(student)
        await session.flush()

        # Link student to mentor
        student.mentor_id = mentor.id
        session.add(student)

        # Admission Application for student
        app_entry = AdmissionApplication(
            user_id=student.id,
            name="P0-12 Student",
            email=student.email,
            phone="9876543210",
            category="General",
        )
        session.add(app_entry)

        # Document for student
        doc = Document(
            user_id=student.id,
            filename=source.name,
            original_filename=source.name,
            file_path=str(source),
            file_type="application/pdf",
            file_size_bytes=source.stat().st_size,
            document_type="aadhaar",
            document_type_display="Aadhaar Card",
            status=DocumentStatus.VERIFIED,
        )
        session.add(doc)
        await session.commit()

        data = {
            "admin": _account(admin),
            "coordinator": _account(coordinator),
            "mentor": _account(mentor),
            "student": _account(student),
            "document_id": str(doc.id),
        }

    yield data

    user_ids = [
        uuid.UUID(data[k]["id"])
        for k in ("admin", "coordinator", "mentor", "student")
    ]
    async with async_session() as session:
        await session.execute(
            delete(Notification).where(Notification.recipient_id.in_(user_ids))
        )
        await session.execute(
            delete(Notification).where(Notification.sender_id.in_(user_ids))
        )
        await session.execute(
            delete(Interview).where(Interview.student_id.in_(user_ids))
        )
        await session.execute(
            delete(FeePayment).where(FeePayment.user_id.in_(user_ids))
        )
        await session.execute(
            delete(Payment).where(Payment.user_id.in_(user_ids))
        )
        await session.execute(
            delete(Document).where(Document.user_id.in_(user_ids))
        )
        await session.execute(
            delete(AdmissionApplication).where(AdmissionApplication.user_id.in_(user_ids))
        )
        await session.execute(
            delete(UserTask).where(UserTask.user_id.in_(user_ids))
        )
        await session.execute(
            delete(UserRoleLink).where(UserRoleLink.user_id.in_(user_ids))
        )
        await session.execute(
            delete(AuditLog).where(AuditLog.user_id.in_(user_ids))
        )
        await session.execute(
            update(User).where(User.mentor_id.in_(user_ids)).values(mentor_id=None)
        )
        await session.execute(
            update(User).where(User.id.in_(user_ids)).values(mentor_id=None)
        )
        await session.execute(
            delete(User).where(User.id.in_(user_ids))
        )
        await session.commit()
    await engine.dispose()


async def _get_audit_logs(action: str, resource_id: str | None = None) -> list[AuditLog]:
    async with async_session() as session:
        stmt = select(AuditLog).where(AuditLog.action == action)
        if resource_id is not None:
            stmt = stmt.where(AuditLog.resource_id == resource_id)
        stmt = stmt.order_by(AuditLog.created_at.desc())
        res = await session.execute(stmt)
        return list(res.scalars().all())


@pytest.mark.asyncio
async def test_admin_application_actions_write_audit_logs(client, accounts):
    admin = accounts["admin"]
    student_id = accounts["student"]["id"]

    # 1. Approve
    resp = await client.post(
        f"/api/v1/admin/applications/{student_id}/approve",
        headers=_auth(admin),
    )
    assert resp.status_code == 200, resp.text
    logs = await _get_audit_logs("application.approved", student_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(admin["id"])
    assert logs[0].resource == "application"
    assert logs[0].success is True

    # 2. Reject
    resp = await client.post(
        f"/api/v1/admin/applications/{student_id}/reject",
        headers=_auth(admin),
    )
    assert resp.status_code == 200, resp.text
    logs = await _get_audit_logs("application.rejected", student_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(admin["id"])
    assert logs[0].resource == "application"

    # 3. Request reupload
    resp = await client.post(
        f"/api/v1/admin/applications/{student_id}/request-reupload",
        headers=_auth(admin),
    )
    assert resp.status_code == 200, resp.text
    logs = await _get_audit_logs("application.reupload_requested", student_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(admin["id"])
    assert logs[0].resource == "application"

    # 4. Resolve discrepancy
    resp = await client.post(
        f"/api/v1/admin/applications/{student_id}/resolve-discrepancy",
        headers=_auth(admin),
        json={"field": "phone", "action": "override", "override_value": "9998887776"},
    )
    assert resp.status_code == 200, resp.text
    logs = await _get_audit_logs("application.discrepancy_resolved", student_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(admin["id"])
    assert logs[0].resource == "application"
    details = json.loads(logs[0].details)
    assert details["field"] == "phone"
    assert details["resolution_action"] == "override"


@pytest.mark.asyncio
async def test_admin_export_data_writes_audit_log(client, accounts):
    admin = accounts["admin"]
    resp = await client.get("/api/v1/admin/export", headers=_auth(admin))
    assert resp.status_code == 200, resp.text

    logs = await _get_audit_logs("export.generated")
    admin_logs = [entry for entry in logs if entry.user_id == uuid.UUID(admin["id"])]
    assert len(admin_logs) >= 1
    assert admin_logs[0].resource == "student_data"
    details = json.loads(admin_logs[0].details)
    assert details["format"] == "csv"
    assert "count" in details


@pytest.mark.asyncio
async def test_admin_assign_mentor_and_delete_user_audit(client, accounts):
    admin = accounts["admin"]
    mentor_id = accounts["mentor"]["id"]

    # Create temporary student to assign and delete
    async with async_session() as session:
        temp_user = User(
            email=f"p0-12-temp-{uuid.uuid4().hex}@example.com",
            full_name="P0-12 Temp User",
            google_id=f"p0-12-temp-{uuid.uuid4().hex}",
            role=UserRole.STUDENT,
        )
        session.add(temp_user)
        await session.commit()
        temp_id = str(temp_user.id)

    try:
        # Assign mentor
        resp = await client.post(
            f"/api/v1/admin/users/{temp_id}/assign-mentor",
            params={"mentor_id": mentor_id},
            headers=_auth(admin),
        )
        assert resp.status_code == 200, resp.text
        logs = await _get_audit_logs("mentor.assigned", temp_id)
        assert len(logs) == 1
        assert logs[0].user_id == uuid.UUID(admin["id"])

        # Delete user
        resp = await client.delete(
            f"/api/v1/admin/users/{temp_id}",
            headers=_auth(admin),
        )
        assert resp.status_code == 204, resp.text
        logs = await _get_audit_logs("user.deleted", temp_id)
        assert len(logs) == 1
        assert logs[0].user_id == uuid.UUID(admin["id"])
        details = json.loads(logs[0].details)
        assert details["deleted_role"] == UserRole.STUDENT.value
    finally:
        async with async_session() as session:
            await session.execute(
                delete(Notification).where(
                    or_(
                        Notification.recipient_id == uuid.UUID(temp_id),
                        Notification.sender_id == uuid.UUID(temp_id),
                    )
                )
            )
            await session.execute(
                delete(AuditLog).where(AuditLog.user_id == uuid.UUID(temp_id))
            )
            await session.execute(
                delete(User).where(User.id == uuid.UUID(temp_id))
            )
            await session.commit()


@pytest.mark.asyncio
async def test_coordinator_status_and_interviews_audit(client, accounts):
    coord = accounts["coordinator"]
    student_id = accounts["student"]["id"]

    # 1. Update student status
    resp = await client.patch(
        f"/api/v1/coordinator/students/{student_id}/status",
        headers=_auth(coord),
        json={"status": "APPROVED"},
    )
    assert resp.status_code == 200, resp.text
    # W7-02: a coordinator "APPROVED" is a screening decision with its own audit
    # action; it must not change admission_status (only admin approve does).
    logs = await _get_audit_logs("coordinator.screening_recorded", student_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(coord["id"])
    details = json.loads(logs[0].details)
    assert details["decision"] == AdmissionStatus.APPROVED.value
    assert details["admission_status"] != AdmissionStatus.APPROVED.value
    assert await _get_audit_logs("coordinator.status_updated", student_id) == []

    # 2. Schedule interview
    resp = await client.post(
        "/api/v1/coordinator/interviews",
        headers=_auth(coord),
        json={
            "student_id": student_id,
            "date": "2026-11-01",
            "time": "10:00 AM",
            "panel": "Panel A",
            "program": "Computer Science",
        },
    )
    assert resp.status_code == 200, resp.text
    interview_id = resp.json()["id"]

    logs = await _get_audit_logs("interview.created", interview_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(coord["id"])

    # 3. Update interview status
    resp = await client.patch(
        f"/api/v1/coordinator/interviews/{interview_id}/status",
        headers=_auth(coord),
        json={"status": "completed"},
    )
    assert resp.status_code == 200, resp.text
    logs = await _get_audit_logs("interview.updated", interview_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(coord["id"])
    details = json.loads(logs[0].details)
    assert details["old_status"] == "scheduled"
    assert details["new_status"] == "completed"


@pytest.mark.asyncio
async def test_mentor_student_removal_audit(client, accounts):
    mentor = accounts["mentor"]
    student_id = accounts["student"]["id"]

    resp = await client.delete(
        f"/api/v1/mentor/students/{student_id}",
        headers=_auth(mentor),
    )
    assert resp.status_code == 200, resp.text
    logs = await _get_audit_logs("mentor.student_removed", student_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(mentor["id"])
    assert logs[0].resource == "student"


@pytest.mark.asyncio
async def test_payment_lifecycle_audit(client, accounts):
    student = accounts["student"]
    fee_amount = fee_catalog.get_fee_amount("admission")

    # 1. Create order
    resp = await client.post(
        "/api/v1/payment/create-order",
        headers=_auth(student),
        json={"amount": fee_amount, "fee_type": "admission"},
    )
    assert resp.status_code == 200, resp.text
    order_id = resp.json()["order_id"]

    logs = await _get_audit_logs("payment.order_created", order_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(student["id"])
    details = json.loads(logs[0].details)
    assert details["amount"] == fee_amount

    # 2. Verify with invalid signature -> payment.failed
    payment_id = f"pay_test_{uuid.uuid4().hex[:8]}"
    resp = await client.post(
        "/api/v1/payment/verify",
        headers=_auth(student),
        json={
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": "invalid_signature",
        },
    )
    assert resp.status_code == 400, resp.text
    logs = await _get_audit_logs("payment.failed", payment_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(student["id"])
    assert logs[0].success is False

    # 3. Verify with valid signature -> payment.captured
    valid_sig = "test_signature"
    resp = await client.post(
        "/api/v1/payment/verify",
        headers=_auth(student),
        json={
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": valid_sig,
        },
    )
    assert resp.status_code == 200, resp.text
    logs = await _get_audit_logs("payment.captured", payment_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(student["id"])
    assert logs[0].success is True


@pytest.mark.asyncio
async def test_knowledge_crud_audit(client, accounts):
    admin = accounts["admin"]

    # 1. Ingest defaults
    resp = await client.post("/api/v1/knowledge/ingest-defaults", headers=_auth(admin))
    assert resp.status_code == 201, resp.text
    logs = await _get_audit_logs("knowledge.defaults_ingested")
    admin_logs = [entry for entry in logs if entry.user_id == uuid.UUID(admin["id"])]
    assert len(admin_logs) >= 1

    # 2. Create entry
    unique_q = f"How to audit knowledge entries? ({uuid.uuid4().hex[:6]})"
    resp = await client.post(
        "/api/v1/knowledge/entries",
        headers=_auth(admin),
        json={
            "question": unique_q,
            "answer": "Every staff mutation must log to audit_logs.",
            "category": KnowledgeCategory.ADMISSION.value,
            "source": "audit_test",
        },
    )
    assert resp.status_code == 201, resp.text
    entry_id = resp.json()["id"]

    logs = await _get_audit_logs("knowledge.created", entry_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(admin["id"])

    # 3. Update entry
    resp = await client.patch(
        f"/api/v1/knowledge/entries/{entry_id}",
        headers=_auth(admin),
        json={"question": unique_q + " Updated"},
    )
    assert resp.status_code == 200, resp.text
    logs = await _get_audit_logs("knowledge.updated", entry_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(admin["id"])

    # 4. Toggle entry
    resp = await client.patch(
        f"/api/v1/knowledge/entries/{entry_id}/toggle",
        headers=_auth(admin),
    )
    assert resp.status_code == 200, resp.text
    logs = await _get_audit_logs("knowledge.toggled", entry_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(admin["id"])

    # 5. Delete entry
    resp = await client.delete(
        f"/api/v1/knowledge/entries/{entry_id}",
        headers=_auth(admin),
    )
    assert resp.status_code == 204, resp.text
    logs = await _get_audit_logs("knowledge.deleted", entry_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(admin["id"])


@pytest.mark.asyncio
async def test_document_deletion_audit(client, accounts, tmp_path):
    student = accounts["student"]
    doc_id = accounts["document_id"]

    # Delete single document
    resp = await client.delete(f"/api/v1/documents/{doc_id}", headers=_auth(student))
    assert resp.status_code == 200, resp.text
    logs = await _get_audit_logs("document.deleted", doc_id)
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(student["id"])

    # Upload fresh doc then clear all
    extra_file = tmp_path / "extra.pdf"
    extra_file.write_text("extra", encoding="utf-8")
    async with async_session() as session:
        extra_doc = Document(
            user_id=uuid.UUID(student["id"]),
            filename="extra.pdf",
            original_filename="extra.pdf",
            file_path=str(extra_file),
            file_type="application/pdf",
            file_size_bytes=5,
            document_type="hsc_marksheet",
            status=DocumentStatus.UPLOADED,
        )
        session.add(extra_doc)
        await session.commit()

    resp = await client.delete("/api/v1/documents/clear", headers=_auth(student))
    assert resp.status_code == 200, resp.text
    logs = await _get_audit_logs("document.cleared")
    student_logs = [entry for entry in logs if entry.user_id == uuid.UUID(student["id"])]
    assert len(student_logs) >= 1
    details = json.loads(student_logs[0].details)
    assert details["deleted_count"] >= 1
