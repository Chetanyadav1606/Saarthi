"""P0-08: two-step verification, coordinator status limits, and file access."""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, or_, update

from app.database import async_session, engine
from app.main import app
from app.models.audit_log import AuditLog
from app.models.document import Document, DocumentStatus
from app.models.notification import Notification
from app.models.role import UserRoleLink
from app.models.task import UserTask
from app.models.user import AdmissionStatus, User, UserRole
from app.services.auth.auth_service import create_access_token
import app.routers.documents as documents_router


def _enum_value(value):
    return value.value if hasattr(value, "value") else value


def _account(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role.value,
        "token": create_access_token(user.id, user.role.value),
    }


def _auth(account: dict) -> dict:
    return {"Authorization": f"Bearer {account['token']}"}


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest_asyncio.fixture
async def accounts(tmp_path):
    source = tmp_path / "p0-08-source.txt"
    source.write_text("P0-08 test document", encoding="utf-8")

    async with async_session() as session:
        mentor = User(
            email=f"p0-08-mentor-{uuid.uuid4().hex}@example.com",
            full_name="P0-08 Mentor",
            google_id=f"p0-08-mentor-{uuid.uuid4().hex}",
            role=UserRole.MENTOR,
        )
        other_mentor = User(
            email=f"p0-08-other-mentor-{uuid.uuid4().hex}@example.com",
            full_name="P0-08 Other Mentor",
            google_id=f"p0-08-other-mentor-{uuid.uuid4().hex}",
            role=UserRole.MENTOR,
        )
        session.add(mentor)
        session.add(other_mentor)
        await session.flush()

        owner = User(
            email=f"p0-08-owner-{uuid.uuid4().hex}@example.com",
            full_name="P0-08 Owner",
            google_id=f"p0-08-owner-{uuid.uuid4().hex}",
            role=UserRole.STUDENT,
            mentor_id=mentor.id,
            admission_status=AdmissionStatus.APPLIED,
            department="Computer Science",
        )
        other_student = User(
            email=f"p0-08-other-student-{uuid.uuid4().hex}@example.com",
            full_name="P0-08 Other Student",
            google_id=f"p0-08-other-student-{uuid.uuid4().hex}",
            role=UserRole.STUDENT,
            department="Computer Science",
        )
        admin = User(
            email=f"p0-08-admin-{uuid.uuid4().hex}@example.com",
            full_name="P0-08 Admin",
            google_id=f"p0-08-admin-{uuid.uuid4().hex}",
            role=UserRole.ADMIN,
        )
        coordinator = User(
            email=f"p0-08-coordinator-{uuid.uuid4().hex}@example.com",
            full_name="P0-08 Coordinator",
            google_id=f"p0-08-coordinator-{uuid.uuid4().hex}",
            role=UserRole.DEPARTMENT_COORDINATOR,
            department="Computer Science",
        )
        session.add(owner)
        session.add(other_student)
        session.add(admin)
        session.add(coordinator)
        await session.flush()

        document = Document(
            user_id=owner.id,
            filename=source.name,
            original_filename=source.name,
            file_path=str(source),
            file_type="text/plain",
            file_size_bytes=source.stat().st_size,
            document_type="aadhaar",
            document_type_display="Aadhaar Card",
            status=DocumentStatus.EXTRACTION_COMPLETED,
        )
        session.add(document)
        await session.commit()

        data = {
            "owner": _account(owner),
            "other_student": _account(other_student),
            "mentor": _account(mentor),
            "other_mentor": _account(other_mentor),
            "admin": _account(admin),
            "coordinator": _account(coordinator),
            "document_id": str(document.id),
            "file_contents": source.read_text(encoding="utf-8"),
        }

    yield data

    user_ids = [
        uuid.UUID(data[key]["id"])
        for key in (
            "owner",
            "other_student",
            "mentor",
            "other_mentor",
            "admin",
            "coordinator",
        )
    ]
    async with async_session() as session:
        await session.execute(
            delete(Notification).where(
                or_(
                    Notification.recipient_id.in_(user_ids),
                    Notification.sender_id.in_(user_ids),
                )
            )
        )
        await session.execute(delete(AuditLog).where(AuditLog.user_id.in_(user_ids)))
        await session.execute(delete(Document).where(Document.user_id.in_(user_ids)))
        await session.execute(delete(UserTask).where(UserTask.user_id.in_(user_ids)))
        await session.execute(
            delete(UserRoleLink).where(UserRoleLink.user_id.in_(user_ids))
        )
        await session.execute(
            update(User).where(User.id.in_(user_ids)).values(mentor_id=None)
        )
        await session.execute(delete(User).where(User.id.in_(user_ids)))
        await session.commit()

    await engine.dispose()


async def _reload_document(document_id: str) -> Document:
    async with async_session() as session:
        document = await session.get(Document, uuid.UUID(document_id))
        assert document is not None
        return document


async def _reload_user(user_id: str) -> User:
    async with async_session() as session:
        user = await session.get(User, uuid.UUID(user_id))
        assert user is not None
        return user


@pytest.mark.asyncio
async def test_mentor_accept_records_recommendation_without_verifying(client, accounts):
    response = await client.patch(
        f"/api/v1/mentor/students/{accounts['owner']['id']}"
        f"/documents/{accounts['document_id']}/verify",
        headers=_auth(accounts["mentor"]),
        json={"status": "verified"},
    )

    assert response.status_code == 200, response.text
    document = await _reload_document(accounts["document_id"])
    assert _enum_value(document.status) == DocumentStatus.EXTRACTION_COMPLETED.value
    assert document.verified_by is None
    assert document.verified_at is None
    review = (document.verification_details or {})["mentor_review"]
    assert review["recommendation"] == "verified"
    assert review["by"] == accounts["mentor"]["id"]


@pytest.mark.asyncio
async def test_mentor_reject_sets_rejected(client, accounts):
    response = await client.patch(
        f"/api/v1/mentor/students/{accounts['owner']['id']}"
        f"/documents/{accounts['document_id']}/verify",
        headers=_auth(accounts["mentor"]),
        json={
            "status": "rejected",
            "rejection_reason": "The scan is blurry.",
            "fix_guidance": "Upload a sharper image.",
        },
    )

    assert response.status_code == 200, response.text
    document = await _reload_document(accounts["document_id"])
    assert _enum_value(document.status) == DocumentStatus.REJECTED.value
    assert document.verified_by == uuid.UUID(accounts["mentor"]["id"])
    assert "The scan is blurry." in document.rejection_reason


@pytest.mark.asyncio
async def test_admin_verify_is_the_only_verified_path(client, accounts):
    verify_url = f"/api/v1/documents/{accounts['document_id']}/verify"

    for actor in ("mentor", "coordinator", "owner"):
        denied = await client.patch(
            verify_url,
            headers=_auth(accounts[actor]),
            json={"status": "verified"},
        )
        assert denied.status_code == 403, (actor, denied.text)

    document = await _reload_document(accounts["document_id"])
    assert _enum_value(document.status) == DocumentStatus.EXTRACTION_COMPLETED.value

    verified = await client.patch(
        verify_url,
        headers=_auth(accounts["admin"]),
        json={"status": "verified"},
    )
    assert verified.status_code == 200, verified.text
    document = await _reload_document(accounts["document_id"])
    assert _enum_value(document.status) == DocumentStatus.VERIFIED.value
    assert document.verified_by == uuid.UUID(accounts["admin"]["id"])
    assert document.verified_at is not None


@pytest.mark.asyncio
async def test_extraction_never_auto_verifies(client, accounts, monkeypatch):
    async with async_session() as session:
        document = await session.get(
            Document, uuid.UUID(accounts["document_id"])
        )
        assert document is not None
        document.status = DocumentStatus.UPLOADED
        session.add(document)
        await session.commit()

    def fake_process_document(_path, filename="", expected_type=""):
        return {
            "documentType": "aadhaar",
            "confidence": 100,
            "documentMatch": True,
            "schemaVersion": "1.0",
            "fields": {"candidateName": "P0-08 Test"},
            "metadata": {
                "source": "test",
                "rawText": "P0-08 test document",
                "extractorModel": "test",
            },
        }

    monkeypatch.setattr(
        documents_router.extraction_pipeline,
        "process_document",
        fake_process_document,
    )

    response = await client.post(
        f"/api/v1/documents/{accounts['document_id']}/process-ocr",
        headers=_auth(accounts["owner"]),
    )

    assert response.status_code == 200, response.text
    document = await _reload_document(accounts["document_id"])
    assert _enum_value(document.status) == DocumentStatus.EXTRACTION_COMPLETED.value
    assert document.verified_by is None


@pytest.mark.asyncio
async def test_document_file_access_is_role_scoped(client, accounts):
    document_id = accounts["document_id"]
    general_url = f"/api/v1/documents/{document_id}/file"
    mentor_url = (
        f"/api/v1/mentor/students/{accounts['owner']['id']}"
        f"/documents/{document_id}/file"
    )
    admin_url = f"/api/v1/admin/documents/{document_id}/file"

    cases = (
        ("owner", general_url, 200),
        ("other_student", general_url, 403),
        ("mentor", general_url, 403),
        ("coordinator", general_url, 403),
        ("admin", general_url, 200),
        ("mentor", mentor_url, 200),
        ("other_mentor", mentor_url, 404),
        ("admin", admin_url, 200),
    )

    for actor, url, expected_status in cases:
        response = await client.get(url, headers=_auth(accounts[actor]))
        assert response.status_code == expected_status, (actor, url, response.text)
        if expected_status == 200:
            assert response.text == accounts["file_contents"]


@pytest.mark.asyncio
async def test_coordinator_cannot_set_verified_or_enrolled(client, accounts):
    url = (
        f"/api/v1/coordinator/students/{accounts['owner']['id']}/status"
    )

    for status in ("DOCUMENTS_VERIFIED", "ENROLLED", "documents_verified", "enrolled"):
        response = await client.patch(
            url,
            headers=_auth(accounts["coordinator"]),
            json={"status": status},
        )
        assert response.status_code == 403, (status, response.text)

    user = await _reload_user(accounts["owner"]["id"])
    assert _enum_value(user.admission_status) == AdmissionStatus.APPLIED.value

    allowed = await client.patch(
        url,
        headers=_auth(accounts["coordinator"]),
        json={"status": "DOCUMENTS_UPLOADED"},
    )
    assert allowed.status_code == 200, allowed.text
    user = await _reload_user(accounts["owner"]["id"])
    assert (
        _enum_value(user.admission_status)
        == AdmissionStatus.DOCUMENTS_UPLOADED.value
    )
