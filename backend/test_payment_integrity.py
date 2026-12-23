"""P0-06: payment amount, ownership, replay, signature and enrollment integrity."""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import delete, func
from sqlmodel import select

from app.config import Settings
from app.database import async_session, engine
from app.main import app
from app.models.audit_log import AuditLog
from app.models.document import Document, DocumentStatus
from app.models.notification import Notification
from app.models.payment import FeePayment, Payment, PaymentStatus
from app.models.role import UserRoleLink
from app.models.task import UserTask
from app.models.user import AdmissionStatus, OnboardingStage, User, UserRole
from app.services import payment_service as payment_service_module
from app.services.auth.auth_service import create_access_token
from app.services.payment_service import (
    PaymentService,
    TOTAL_ADMISSION_FEE,
    payment_service,
)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def local_payment_switches(monkeypatch):
    """Keep tests deterministic and offline: no real Razorpay credentials."""
    monkeypatch.setattr(payment_service_module.settings, "APP_ENV", "development")
    monkeypatch.setattr(payment_service_module.settings, "RAZORPAY_TEST_MODE", True)
    monkeypatch.setattr(payment_service_module.settings, "PAYMENT_DEMO_MODE", False)
    monkeypatch.setattr(payment_service, "key_id", "")
    monkeypatch.setattr(payment_service, "key_secret", "")


@pytest_asyncio.fixture
async def user_factory():
    created: list[uuid.UUID] = []

    async def _create(
        *,
        admission_status: AdmissionStatus = AdmissionStatus.NOT_APPLIED,
        fee_quota: str | None = None,
        doc_status: DocumentStatus | None = None,
    ) -> dict:
        async with async_session() as session:
            user = User(
                email=f"p0-06-{uuid.uuid4().hex}@example.com",
                full_name="P0-06 Test User",
                google_id=f"p0-06-{uuid.uuid4().hex}",
                role=UserRole.STUDENT,
                admission_status=admission_status,
                fee_quota=fee_quota,
            )
            session.add(user)
            await session.flush()

            if doc_status is not None:
                session.add(
                    Document(
                        user_id=user.id,
                        filename="test-document.pdf",
                        original_filename="test-document.pdf",
                        file_path="tests/test-document.pdf",
                        file_type="application/pdf",
                        file_size_bytes=1,
                        document_type="aadhaar",
                        status=doc_status,
                    )
                )

            await session.commit()
            data = {
                "id": str(user.id),
                "email": user.email,
                "token": create_access_token(user.id, UserRole.STUDENT.value),
            }

        created.append(uuid.UUID(data["id"]))
        return data

    yield _create

    async with async_session() as session:
        await session.execute(
            delete(Notification).where(Notification.recipient_id.in_(created))
        )
        await session.execute(delete(FeePayment).where(FeePayment.user_id.in_(created)))
        await session.execute(delete(Payment).where(Payment.user_id.in_(created)))
        await session.execute(delete(Document).where(Document.user_id.in_(created)))
        await session.execute(delete(UserTask).where(UserTask.user_id.in_(created)))
        await session.execute(
            delete(UserRoleLink).where(UserRoleLink.user_id.in_(created))
        )
        await session.execute(delete(AuditLog).where(AuditLog.user_id.in_(created)))
        await session.execute(delete(User).where(User.id.in_(created)))
        await session.commit()
    await engine.dispose()


def _auth(account: dict) -> dict:
    return {"Authorization": f"Bearer {account['token']}"}


async def _create_order(
    client: AsyncClient,
    account: dict,
    *,
    amount: int = TOTAL_ADMISSION_FEE,
    fee_type: str = "admission_full",
):
    return await client.post(
        "/api/v1/payment/create-order",
        headers=_auth(account),
        json={"amount": amount, "fee_type": fee_type},
    )


async def _verify(
    client: AsyncClient,
    account: dict,
    *,
    order_id: str,
    payment_id: str,
    signature: str = "test_signature",
):
    return await client.post(
        "/api/v1/payment/verify",
        headers=_auth(account),
        json={
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature,
            "payment_method": "upi",
        },
    )


async def _payment_for_order(order_id: str) -> FeePayment | None:
    async with async_session() as session:
        result = await session.execute(
            select(FeePayment).where(FeePayment.order_id == order_id)
        )
        return result.scalars().first()


async def _notification_titles(user_id: str) -> list[str]:
    async with async_session() as session:
        result = await session.execute(
            select(Notification.title).where(
                Notification.recipient_id == uuid.UUID(user_id)
            )
        )
        return list(result.scalars().all())


@pytest.mark.asyncio
async def test_create_order_rejects_mismatched_client_amount(client, user_factory):
    account = await user_factory()

    response = await _create_order(client, account, amount=1)

    assert response.status_code == 400, response.text
    assert "amount mismatch" in response.json()["detail"].lower()
    async with async_session() as session:
        count = await session.execute(
            select(func.count(FeePayment.id)).where(
                FeePayment.user_id == uuid.UUID(account["id"])
            )
        )
        assert count.scalar() == 0


@pytest.mark.asyncio
async def test_create_order_uses_the_server_fee_catalogue(client, user_factory):
    account = await user_factory()

    response = await _create_order(client, account, amount=TOTAL_ADMISSION_FEE)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["amount"] == TOTAL_ADMISSION_FEE
    assert body["amount_in_paise"] == TOTAL_ADMISSION_FEE * 100
    assert body["order_id"].startswith("order_test_")


@pytest.mark.asyncio
async def test_management_quota_cannot_pay_the_merit_amount(client, user_factory):
    account = await user_factory(fee_quota="management")

    merit_amount = await _create_order(client, account, amount=TOTAL_ADMISSION_FEE)
    assert merit_amount.status_code == 400, merit_amount.text

    management_amount = await _create_order(client, account, amount=150_000)
    assert management_amount.status_code == 200, management_amount.text
    assert management_amount.json()["amount"] == 150_000


@pytest.mark.asyncio
async def test_unknown_order_never_creates_a_captured_payment(client, user_factory):
    account = await user_factory()

    response = await _verify(
        client,
        account,
        order_id=f"order_missing_{uuid.uuid4().hex}",
        payment_id=f"pay_missing_{uuid.uuid4().hex}",
    )

    assert response.status_code == 404, response.text
    async with async_session() as session:
        count = await session.execute(
            select(func.count(FeePayment.id)).where(
                FeePayment.user_id == uuid.UUID(account["id"])
            )
        )
        assert count.scalar() == 0


@pytest.mark.asyncio
async def test_order_ownership_is_enforced(client, user_factory):
    owner = await user_factory()
    attacker = await user_factory()

    order = await _create_order(client, owner)
    assert order.status_code == 200, order.text
    order_id = order.json()["order_id"]

    response = await _verify(
        client,
        attacker,
        order_id=order_id,
        payment_id=f"pay_attacker_{uuid.uuid4().hex}",
    )

    assert response.status_code == 403, response.text
    payment = await _payment_for_order(order_id)
    assert payment is not None
    assert payment.status == PaymentStatus.CREATED.value
    assert payment.payment_id is None


@pytest.mark.asyncio
async def test_invalid_signature_does_not_capture(client, user_factory):
    account = await user_factory()

    order = await _create_order(client, account)
    assert order.status_code == 200, order.text
    order_id = order.json()["order_id"]

    response = await _verify(
        client,
        account,
        order_id=order_id,
        payment_id=f"pay_bad_signature_{uuid.uuid4().hex}",
        signature="wrong_signature",
    )

    assert response.status_code == 400, response.text
    payment = await _payment_for_order(order_id)
    assert payment is not None
    assert payment.status == PaymentStatus.CREATED.value
    assert payment.payment_id is None


@pytest.mark.asyncio
async def test_captured_order_rejects_a_different_payment_id(client, user_factory):
    account = await user_factory()

    order = await _create_order(client, account)
    assert order.status_code == 200, order.text
    order_id = order.json()["order_id"]

    first = await _verify(
        client,
        account,
        order_id=order_id,
        payment_id=f"pay_original_{uuid.uuid4().hex}",
    )
    assert first.status_code == 200, first.text

    second = await _verify(
        client,
        account,
        order_id=order_id,
        payment_id=f"pay_different_{uuid.uuid4().hex}",
    )
    assert second.status_code == 409, second.text

    payment = await _payment_for_order(order_id)
    assert payment is not None
    assert payment.payment_id == first.json()["payment_id"]
    assert await _notification_titles(account["id"]) == ["Fee Payment Received"]


@pytest.mark.asyncio
async def test_tampered_order_amount_cannot_be_captured(client, user_factory):
    account = await user_factory()

    order = await _create_order(client, account)
    assert order.status_code == 200, order.text
    order_id = order.json()["order_id"]

    # Simulate an old ₹1 order created before server-derived amounts existed.
    async with async_session() as session:
        result = await session.execute(
            select(FeePayment).where(FeePayment.order_id == order_id)
        )
        payment = result.scalars().one()
        payment.amount = 1
        payment.amount_in_paise = 100
        session.add(payment)
        await session.commit()

    response = await _verify(
        client,
        account,
        order_id=order_id,
        payment_id=f"pay_tampered_{uuid.uuid4().hex}",
    )

    assert response.status_code == 400, response.text
    assert "amount" in response.json()["detail"].lower()
    payment = await _payment_for_order(order_id)
    assert payment is not None
    assert payment.status == PaymentStatus.CREATED.value


@pytest.mark.asyncio
async def test_verify_is_idempotent_and_does_not_reenroll(client, user_factory):
    account = await user_factory(
        admission_status=AdmissionStatus.APPROVED,
        doc_status=DocumentStatus.VERIFIED,
    )

    order = await _create_order(client, account)
    assert order.status_code == 200, order.text
    order_id = order.json()["order_id"]
    payment_id = f"pay_replay_{uuid.uuid4().hex}"

    first = await _verify(client, account, order_id=order_id, payment_id=payment_id)
    assert first.status_code == 200, first.text
    first_body = first.json()
    assert first_body["success"] is True
    assert first_body["admission_status"] == AdmissionStatus.ENROLLED.value
    assert first_body["stage"] == OnboardingStage.ORIENTATION.value
    assert first_body["amount_paid"] == TOTAL_ADMISSION_FEE

    second = await _verify(client, account, order_id=order_id, payment_id=payment_id)
    assert second.status_code == 200, second.text
    second_body = second.json()
    assert second_body["payment_id"] == first_body["payment_id"]
    assert second_body["receipt_number"] == first_body["receipt_number"]
    assert second_body["amount_paid"] == first_body["amount_paid"]
    assert second_body["admission_status"] == AdmissionStatus.ENROLLED.value

    assert await _notification_titles(account["id"]) == ["Admission Confirmed"]

    payment = await _payment_for_order(order_id)
    assert payment is not None
    assert payment.status == PaymentStatus.CAPTURED.value
    async with async_session() as session:
        count = await session.execute(
            select(func.count(FeePayment.id)).where(FeePayment.order_id == order_id)
        )
        assert count.scalar() == 1


@pytest.mark.asyncio
async def test_installments_enroll_only_after_the_full_fee(client, user_factory):
    account = await user_factory(
        admission_status=AdmissionStatus.APPROVED,
        doc_status=DocumentStatus.VERIFIED,
    )

    first_order = await _create_order(
        client, account, amount=72_600, fee_type="admission_installment_1"
    )
    assert first_order.status_code == 200, first_order.text
    first_verify = await _verify(
        client,
        account,
        order_id=first_order.json()["order_id"],
        payment_id=f"pay_first_{uuid.uuid4().hex}",
    )
    assert first_verify.status_code == 200, first_verify.text
    assert first_verify.json()["admission_status"] != AdmissionStatus.ENROLLED.value

    summary = await client.get("/api/v1/payment/summary", headers=_auth(account))
    assert summary.status_code == 200, summary.text
    summary_body = summary.json()
    assert summary_body["amount_pending"] == 48_400
    installments = {
        item["fee_type"]: item["amount"]
        for item in summary_body["available_installments"]
    }
    assert installments["admission_full"] == 48_400
    assert installments["admission_installment_2"] == 48_400
    assert "admission_installment_1" not in installments

    second_order = await _create_order(
        client, account, amount=48_400, fee_type="admission_installment_2"
    )
    assert second_order.status_code == 200, second_order.text
    second_verify = await _verify(
        client,
        account,
        order_id=second_order.json()["order_id"],
        payment_id=f"pay_second_{uuid.uuid4().hex}",
    )
    assert second_verify.status_code == 200, second_verify.text
    assert (
        second_verify.json()["admission_status"] == AdmissionStatus.ENROLLED.value
    )


@pytest.mark.parametrize(
    "admission_status,doc_status",
    [
        (AdmissionStatus.APPROVED, None),
        (AdmissionStatus.DOCUMENTS_VERIFIED, DocumentStatus.VERIFIED),
        (AdmissionStatus.APPROVED, DocumentStatus.UPLOADED),
    ],
)
@pytest.mark.asyncio
async def test_payment_captures_but_does_not_enroll_without_both_gates(
    client, user_factory, admission_status, doc_status
):
    account = await user_factory(
        admission_status=admission_status,
        doc_status=doc_status,
    )

    order = await _create_order(client, account)
    assert order.status_code == 200, order.text
    order_id = order.json()["order_id"]

    response = await _verify(
        client,
        account,
        order_id=order_id,
        payment_id=f"pay_gate_{uuid.uuid4().hex}",
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["success"] is True
    assert body["admission_status"] != AdmissionStatus.ENROLLED.value
    assert body["stage"] != OnboardingStage.ORIENTATION.value
    assert "pending" in body["message"].lower()
    assert "Fee Payment Received" in await _notification_titles(account["id"])

    payment = await _payment_for_order(order_id)
    assert payment is not None
    assert payment.status == PaymentStatus.CAPTURED.value


@pytest.mark.asyncio
async def test_demo_enrollment_requires_the_explicit_flag(
    client, user_factory, monkeypatch
):
    account = await user_factory()

    order = await _create_order(client, account)
    order_id = order.json()["order_id"]
    normal = await _verify(
        client,
        account,
        order_id=order_id,
        payment_id=f"pay_normal_{uuid.uuid4().hex}",
    )
    assert normal.status_code == 200, normal.text
    assert normal.json()["admission_status"] != AdmissionStatus.ENROLLED.value

    monkeypatch.setattr(payment_service_module.settings, "PAYMENT_DEMO_MODE", True)
    demo_account = await user_factory()
    demo_order = await _create_order(client, demo_account)
    assert demo_order.status_code == 200, demo_order.text
    demo = await _verify(
        client,
        demo_account,
        order_id=demo_order.json()["order_id"],
        payment_id=f"pay_demo_{uuid.uuid4().hex}",
    )
    assert demo.status_code == 200, demo.text
    assert demo.json()["admission_status"] == AdmissionStatus.ENROLLED.value


def test_production_config_rejects_test_mode_and_demo_mode():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="production-secret-with-sufficient-entropy-12345",
            CORS_ORIGINS=["https://saarthi.dev"],
            RAZORPAY_TEST_MODE=True,
            PAYMENT_DEMO_MODE=False,
        )

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            APP_ENV="production",
            JWT_SECRET_KEY="production-secret-with-sufficient-entropy-12345",
            CORS_ORIGINS=["https://saarthi.dev"],
            RAZORPAY_TEST_MODE=False,
            PAYMENT_DEMO_MODE=True,
        )

    Settings(
        _env_file=None,
        APP_ENV="production",
        JWT_SECRET_KEY="production-secret-with-sufficient-entropy-12345",
        CORS_ORIGINS=["https://saarthi.dev"],
        RAZORPAY_TEST_MODE=False,
        PAYMENT_DEMO_MODE=False,
    )


def test_production_disables_mock_signatures(monkeypatch):
    monkeypatch.setattr(payment_service_module.settings, "APP_ENV", "production")
    monkeypatch.setattr(payment_service_module.settings, "RAZORPAY_TEST_MODE", True)

    assert (
        payment_service.verify_signature(
            "order_test", "pay_test", "test_signature"
        )
        is False
    )


def test_service_does_not_ship_hardcoded_gateway_keys(monkeypatch):
    monkeypatch.setattr(payment_service_module.settings, "RAZORPAY_KEY_ID", "")
    monkeypatch.setattr(payment_service_module.settings, "RAZORPAY_KEY_SECRET", "")

    service = PaymentService()

    assert service.key_id == ""
    assert service.key_secret == ""


@pytest.mark.asyncio
async def test_legacy_mock_payment_is_gone_and_cannot_enroll(client, user_factory):
    account = await user_factory()

    response = await client.post(
        "/api/v1/payments/pay",
        headers=_auth(account),
        json={"fee_type": "admission"},
    )

    assert response.status_code in (404, 405), response.text
    async with async_session() as session:
        user = await session.get(User, uuid.UUID(account["id"]))
        assert user.admission_status != AdmissionStatus.ENROLLED
        count = await session.execute(
            select(func.count(Payment.id)).where(
                Payment.user_id == uuid.UUID(account["id"])
            )
        )
        assert count.scalar() == 0
