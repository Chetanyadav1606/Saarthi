"""A request that flushes its writes must still save them (the student's form was silently lost)."""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.database import async_session, engine
from app.main import app
from app.models.admission_application import AdmissionApplication
from app.models.document import Document, DocumentStatus
from app.models.user import User, UserRole
from app.services.auth.auth_service import create_access_token

URL = "/api/v1/admission/application"


@pytest_asyncio.fixture
async def student():
    async with async_session() as session:
        user = User(
            email=f"flush_{uuid.uuid4().hex[:10]}@example.com", full_name="Flush Student",
            role=UserRole.STUDENT, google_id=f"gid_{uuid.uuid4().hex[:10]}",
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
    headers = {"Authorization": f"Bearer {create_access_token(user.id, user.role.value)}"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test", headers=headers) as client:
        yield client, user.id
    async with async_session() as session:
        for table in (AdmissionApplication, Document):
            await session.execute(delete(table).where(table.user_id == user.id))
        await session.execute(delete(User).where(User.id == user.id))
        await session.commit()
    await engine.dispose()


@pytest.mark.asyncio
async def test_saved_form_is_there_on_the_next_request(student):
    client, _ = student
    first = await client.patch(URL, json={"city": "Nashik"})
    assert first.status_code == 200 and first.json()["city"] == "Nashik"
    assert (await client.get(URL)).json()["city"] == "Nashik"

    # The second save updates an existing row instead of creating one.
    await client.patch(URL, json={"city": "Pune"})
    assert (await client.get(URL)).json()["city"] == "Pune"


@pytest.mark.asyncio
async def test_auto_filled_details_are_there_on_the_next_request(student):
    client, user_id = student
    async with async_session() as session:
        session.add(Document(
            user_id=user_id, filename="a.pdf", original_filename="a.pdf", file_path="none.pdf",
            file_type="application/pdf", file_size_bytes=1, document_type="aadhaar",
            status=DocumentStatus.EXTRACTION_COMPLETED,
            extracted_fields={"fields": {"dateOfBirth": "12/04/2005"}},
        ))
        await session.commit()
    filled = await client.post("/api/v1/admission/auto-fill")
    assert "date_of_birth" in filled.json()["auto_filled_fields"]
    assert (await client.get(URL)).json()["date_of_birth"] == "2005-04-12"
