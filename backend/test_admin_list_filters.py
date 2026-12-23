"""List filters behind the redesigned staff screens: review queue, mentor assignment, user search."""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.database import async_session, engine
from app.main import app
from app.models.document import Document, DocumentStatus
from app.models.user import User, UserRole
from app.services.auth.auth_service import create_access_token


@pytest_asyncio.fixture
async def data():
    tag = uuid.uuid4().hex[:10]
    people = {
        name: User(email=f"{name}_{tag}@example.com", full_name=f"{name} {tag}", role=role, google_id=f"gid_{name}_{tag}")
        for name, role in {
            "admin": UserRole.ADMIN, "sysadmin": UserRole.SYSTEM_ADMIN, "mentor": UserRole.MENTOR,
            "alone": UserRole.STUDENT, "guided": UserRole.STUDENT,
        }.items()
    }
    people["sysadmin"].is_system_admin = True
    async with async_session() as session:
        session.add_all(people.values())
        await session.commit()
        for person in people.values():
            await session.refresh(person)
        people["guided"].mentor_id = people["mentor"].id
        for status in DocumentStatus:
            session.add(Document(
                user_id=people["alone"].id, filename=f"{status.value}.pdf", original_filename=f"{status.value}.pdf",
                file_path="none.pdf", file_type="application/pdf", file_size_bytes=1,
                document_type="aadhaar", status=status,
            ))
        await session.commit()
        ids = {name: person.id for name, person in people.items()}
        headers = {
            name: {"Authorization": f"Bearer {create_access_token(person.id, person.role.value)}"}
            for name, person in people.items()
        }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client, tag, ids, headers
    async with async_session() as session:
        await session.execute(delete(Document).where(Document.user_id == ids["alone"]))
        await session.execute(delete(User).where(User.id.in_([ids["alone"], ids["guided"]])))
        await session.execute(delete(User).where(User.id.in_(list(ids.values()))))
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_all_documents_accepts_several_statuses(data):
    client, _, ids, headers = data
    url = "/api/v1/admin/all-documents"
    response = await client.get(url, params={"status": "uploaded,extraction_completed", "limit": 200}, headers=headers["admin"])
    assert response.status_code == 200, response.text
    assert {d["status"] for d in response.json()} == {"uploaded", "extraction_completed"}
    mine = [d["status"] for d in response.json() if d["student"]["id"] == str(ids["alone"])]
    assert sorted(mine) == ["extraction_completed", "uploaded"]

    one = await client.get(url, params={"status": "REJECTED", "limit": 200}, headers=headers["admin"])
    assert {d["status"] for d in one.json()} == {"rejected"}
    assert (await client.get(url, params={"status": "nonsense"}, headers=headers["admin"])).status_code == 422


@pytest.mark.asyncio
async def test_applications_can_be_limited_to_students_without_a_mentor(data):
    client, tag, ids, headers = data
    url = "/api/v1/admin/applications"
    everyone = await client.get(url, params={"search": tag}, headers=headers["admin"])
    assert {a["id"] for a in everyone.json()} == {str(ids["alone"]), str(ids["guided"])}
    free = await client.get(url, params={"search": tag, "unassigned": "true"}, headers=headers["admin"])
    assert [a["id"] for a in free.json()] == [str(ids["alone"])]


@pytest.mark.asyncio
async def test_sysadmin_user_search_matches_name_or_email_and_role(data):
    client, tag, ids, headers = data
    url = "/api/v1/sysadmin/users"
    found = await client.get(url, params={"search": tag.upper()}, headers=headers["sysadmin"])
    assert {u["id"] for u in found.json()} == {str(i) for i in ids.values()}
    mentors = await client.get(url, params={"search": tag, "role": "mentor"}, headers=headers["sysadmin"])
    assert [u["id"] for u in mentors.json()] == [str(ids["mentor"])]
    assert (await client.get(url, params={"search": tag}, headers=headers["admin"])).status_code == 403


@pytest.mark.asyncio
async def test_duplicate_endpoints_are_gone(data):
    client, _, ids, headers = data
    student = ids["alone"]
    for method, path in (
        ("GET", "/roles/"), ("POST", f"/roles/users/{student}/assign"), ("GET", "/users/"), ("GET", f"/users/{student}"),
        ("GET", "/admin/users"), ("GET", "/admin/system"), ("GET", "/admin/dashboard/refresh"),
        ("GET", f"/admin/students/{student}/documents"), ("GET", "/admin/students/document-summary"),
        ("GET", "/mentor/dashboard"), ("POST", "/documents/generate-profile"), ("POST", "/admission/apply-profile"),
        ("GET", "/payments/fees"), ("POST", "/payments/pay"), ("POST", "/merge"),
    ):
        response = await client.request(method, f"/api/v1{path}", headers=headers["sysadmin"])
        assert response.status_code in (404, 405), f"{method} {path}: {response.status_code}"
