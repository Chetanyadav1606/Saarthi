"""W7-02: enrollment authority.

* A department coordinator's approve/reject is recorded as screening
  (users.screening_status) and never writes admission_status.
* Enrollment needs an admin approval (admission_status APPROVED, which only the
  admin approve endpoint writes) and every uploaded document VERIFIED, not just
  one (the old LIMIT 1 check).
"""

import json
import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlmodel import select

from app.database import async_session
from app.main import app
from app.models.admission_application import AdmissionApplication
from app.models.audit_log import AuditLog
from app.models.document import Document, DocumentStatus
from app.models.notification import Notification
from app.models.payment import FeePayment, PaymentStatus
from app.models.task import UserTask
from app.models.user import AdmissionStatus, User, UserRole
from app.services import payment_service as payment_service_module
from app.services.admission.enrollment_rules import document_gate
from app.services.auth.auth_service import create_access_token
from app.services.payment_service import TOTAL_ADMISSION_FEE, payment_service

DEPT = "Computer Engineering (W7-02)"


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture(autouse=True)
def offline_payments(monkeypatch):
    """Razorpay test mode, no demo shortcut, no real credentials (as test_payment_integrity)."""
    monkeypatch.setattr(payment_service_module.settings, "APP_ENV", "development")
    monkeypatch.setattr(payment_service_module.settings, "RAZORPAY_TEST_MODE", True)
    monkeypatch.setattr(payment_service_module.settings, "PAYMENT_DEMO_MODE", False)
    monkeypatch.setattr(payment_service, "key_id", "")
    monkeypatch.setattr(payment_service, "key_secret", "")


@pytest_asyncio.fixture
async def people():
    """A coordinator, an admin and a factory for students in the coordinator's department."""
    created: list[uuid.UUID] = []

    async def _user(role: UserRole, **extra) -> User:
        tag = uuid.uuid4().hex
        async with async_session() as session:
            user = User(
                email=f"w7-02-{role.value}-{tag}@example.com",
                full_name=f"W7-02 {role.value}",
                google_id=f"w7-02-{tag}",
                role=role,
                **extra,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
        created.append(user.id)
        return user

    coordinator = await _user(UserRole.DEPARTMENT_COORDINATOR, department=DEPT)
    admin = await _user(UserRole.ADMIN)

    async def student(doc_statuses: list[DocumentStatus], status=AdmissionStatus.APPLIED) -> User:
        user = await _user(UserRole.STUDENT, department=DEPT, admission_status=status)
        async with async_session() as session:
            session.add(AdmissionApplication(user_id=user.id))
            for i, doc_status in enumerate(doc_statuses):
                session.add(
                    Document(
                        user_id=user.id,
                        filename=f"doc-{i}.pdf",
                        original_filename=f"doc-{i}.pdf",
                        file_path=f"tests/doc-{i}.pdf",
                        file_type="application/pdf",
                        file_size_bytes=1,
                        document_type=["aadhaar", "ssc_marksheet", "hsc_marksheet"][i % 3],
                        status=doc_status,
                    )
                )
            await session.commit()
        return user

    yield {"coordinator": coordinator, "admin": admin, "student": student}

    async with async_session() as session:
        for model, column in (
            (Notification, Notification.recipient_id),
            (FeePayment, FeePayment.user_id),
            (Document, Document.user_id),
            (UserTask, UserTask.user_id),
            (AdmissionApplication, AdmissionApplication.user_id),
            (AuditLog, AuditLog.user_id),
        ):
            await session.execute(delete(model).where(column.in_(created)))
        await session.execute(delete(User).where(User.id.in_(created)))
        await session.commit()


def _auth(user: User) -> dict:
    role = user.role.value if hasattr(user.role, "value") else user.role
    return {"Authorization": f"Bearer {create_access_token(user.id, role)}"}


async def _reload(user_id: uuid.UUID) -> User:
    async with async_session() as session:
        return await session.get(User, user_id)


async def _pay_full_fee(client: AsyncClient, student: User) -> dict:
    order = await client.post(
        "/api/v1/payment/create-order",
        headers=_auth(student),
        json={"amount": TOTAL_ADMISSION_FEE, "fee_type": "admission_full"},
    )
    assert order.status_code == 200, order.text
    order_id = order.json()["order_id"]
    verify = await client.post(
        "/api/v1/payment/verify",
        headers=_auth(student),
        json={
            "razorpay_order_id": order_id,
            "razorpay_payment_id": f"pay_w702_{uuid.uuid4().hex}",
            "razorpay_signature": "test_signature",
            "payment_method": "upi",
        },
    )
    assert verify.status_code == 200, verify.text
    async with async_session() as session:
        payment = (
            await session.execute(select(FeePayment).where(FeePayment.order_id == order_id))
        ).scalars().first()
    assert payment is not None and payment.status == PaymentStatus.CAPTURED.value
    return verify.json()


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ["APPROVED", "REJECTED", "approved"])
async def test_coordinator_decision_is_screening_only(client, people, decision):
    student = await people["student"]([DocumentStatus.VERIFIED])
    coordinator = people["coordinator"]

    resp = await client.patch(
        f"/api/v1/coordinator/students/{student.id}/status",
        headers=_auth(coordinator),
        json={"status": decision},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["screening_status"] == decision.upper()
    assert body["admission_status"] == AdmissionStatus.APPLIED.value

    reloaded = await _reload(student.id)
    assert reloaded.admission_status == AdmissionStatus.APPLIED  # untouched
    assert reloaded.screening_status == decision.upper()
    assert reloaded.screened_by == coordinator.id
    assert reloaded.screened_at is not None

    async with async_session() as session:
        logs = (
            await session.execute(
                select(AuditLog).where(
                    AuditLog.action == "coordinator.screening_recorded",
                    AuditLog.resource_id == str(student.id),
                )
            )
        ).scalars().all()
    assert len(logs) == 1
    assert logs[0].user_id == coordinator.id
    assert json.loads(logs[0].details)["decision"] == decision.upper()


@pytest.mark.asyncio
async def test_coordinator_approval_plus_full_fee_does_not_enroll(client, people):
    """The W7-02 bug: coordinator APPROVED + one verified doc + full fee used to enroll."""
    student = await people["student"]([DocumentStatus.VERIFIED, DocumentStatus.VERIFIED])
    screened = await client.patch(
        f"/api/v1/coordinator/students/{student.id}/status",
        headers=_auth(people["coordinator"]),
        json={"status": "APPROVED"},
    )
    assert screened.status_code == 200, screened.text

    body = await _pay_full_fee(client, student)

    assert body["admission_status"] != AdmissionStatus.ENROLLED.value
    assert "admin approval" in body["message"].lower()
    assert (await _reload(student.id)).admission_status == AdmissionStatus.APPLIED


@pytest.mark.asyncio
async def test_admin_approval_with_one_unverified_document_does_not_enroll(client, people):
    """Even an APPROVED student is not enrolled while any document is unverified."""
    student = await people["student"](
        [DocumentStatus.VERIFIED, DocumentStatus.EXTRACTION_COMPLETED],
        status=AdmissionStatus.APPROVED,
    )

    body = await _pay_full_fee(client, student)

    assert body["admission_status"] != AdmissionStatus.ENROLLED.value
    assert "verified documents" in body["message"].lower()


@pytest.mark.asyncio
async def test_admin_approval_all_verified_and_full_fee_enrolls(client, people):
    student = await people["student"]([DocumentStatus.VERIFIED, DocumentStatus.VERIFIED])

    approved = await client.post(
        f"/api/v1/admin/applications/{student.id}/approve", headers=_auth(people["admin"])
    )
    assert approved.status_code == 200, approved.text

    body = await _pay_full_fee(client, student)

    assert body["admission_status"] == AdmissionStatus.ENROLLED.value
    assert (await _reload(student.id)).admission_status == AdmissionStatus.ENROLLED


@pytest.mark.asyncio
async def test_admin_approve_still_works_after_coordinator_screening(client, people):
    student = await people["student"]([DocumentStatus.VERIFIED])
    await client.patch(
        f"/api/v1/coordinator/students/{student.id}/status",
        headers=_auth(people["coordinator"]),
        json={"status": "APPROVED"},
    )

    approved = await client.post(
        f"/api/v1/admin/applications/{student.id}/approve", headers=_auth(people["admin"])
    )
    assert approved.status_code == 200, approved.text
    reloaded = await _reload(student.id)
    assert reloaded.admission_status == AdmissionStatus.APPROVED
    assert reloaded.screening_status == "APPROVED"


@pytest.mark.asyncio
async def test_admin_approve_rejects_partially_verified_documents(client, people):
    student = await people["student"]([DocumentStatus.VERIFIED, DocumentStatus.UPLOADED])

    resp = await client.post(
        f"/api/v1/admin/applications/{student.id}/approve", headers=_auth(people["admin"])
    )
    assert resp.status_code == 409
    assert "not verified" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_document_gate_counts_every_document(people):
    none = await people["student"]([])
    partial = await people["student"]([DocumentStatus.VERIFIED, DocumentStatus.REJECTED])
    full = await people["student"]([DocumentStatus.VERIFIED, DocumentStatus.VERIFIED])

    async with async_session() as session:
        g_none = await document_gate(session, none.id)
        g_partial = await document_gate(session, partial.id)
        g_full = await document_gate(session, full.id)

    assert (g_none.ok, g_none.reason) == (False, "No documents uploaded")
    assert g_partial.ok is False and g_partial.total == 2
    assert g_partial.unverified_names == ("ssc_marksheet",)
    assert g_full.ok is True and g_full.reason is None
