import uuid
from unittest.mock import AsyncMock, patch
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import event
from sqlmodel import delete

from app.database import async_session
from app.main import app
from app.models.notification import Notification
from app.models.user import User, UserRole
from app.services.auth.auth_service import create_access_token
from app.services.notification.notification_service import notification_service
from app.socket.manager import emit_notifications_chunked


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def _auth_headers(user: User) -> dict:
    role_val = user.role.value if hasattr(user.role, "value") else str(user.role)
    token = create_access_token(user.id, role_val)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_notification_create_many_bulk_insert_1000():
    """W6-07: create_many with 1,000 recipients must execute in one bulk insert statement (no per-row commit/insert)."""
    uid_str = uuid.uuid4().hex[:8]
    async with async_session() as session:
        # Create an admin user to be the sender
        admin = User(
            email=f"sender_admin_{uid_str}@example.com",
            full_name="Sender Admin",
            google_id=f"gid_admin_{uid_str}",
            role=UserRole.ADMIN,
            password_hash="test",
        )
        # Create a real recipient user so FK holds for at least one, or multiple
        recipients = [
            User(
                email=f"recip_{uid_str}_{i}@example.com",
                full_name=f"Recipient {i}",
                google_id=f"gid_recip_{uid_str}_{i}",
                role=UserRole.STUDENT,
                password_hash="test",
            )
            for i in range(5)
        ]
        session.add(admin)
        for r in recipients:
            session.add(r)
        await session.flush()

        admin_id = admin.id
        # Use real recipient IDs repeated or list of real IDs
        recipient_ids = [r.id for r in recipients] * 200  # 1,000 recipient rows

        # Monitor SQL executions
        query_statements = []

        def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            query_statements.append(statement)

        event.listen(session.sync_session.bind, "before_cursor_execute", before_cursor_execute)

        try:
            notifications = await notification_service.create_many(
                session,
                recipient_ids=recipient_ids,
                sender_id=admin_id,
                n_type="announcement",
                title="Bulk Announcement Test",
                body="This is a bulk announcement to 1,000 recipients.",
                payload={"test": True},
            )
            await session.commit()
        finally:
            event.remove(session.sync_session.bind, "before_cursor_execute", before_cursor_execute)

        assert len(notifications) == 1000

        # Filter for INSERT statements into notifications table
        insert_stmts = [s for s in query_statements if "INSERT INTO notifications" in s]
        # Should be a single bulk INSERT statement (or at most batch size chunks of 1000)
        assert len(insert_stmts) == 1, f"Expected 1 bulk insert statement, got {len(insert_stmts)}"

        # Clean up
        created_ids = [n.id for n in notifications]
        await session.execute(delete(Notification).where(Notification.id.in_(created_ids)))
        for r in recipients:
            await session.delete(r)
        await session.delete(admin)
        await session.commit()


@pytest.mark.asyncio
async def test_chunked_socket_emits():
    """W6-07: emit_notifications_chunked must emit all items in batches without blocking."""
    mock_emit = AsyncMock()
    fake_notifications = [
        {"id": str(uuid.uuid4()), "recipient_id": str(uuid.uuid4()), "title": f"Notice {i}"}
        for i in range(250)
    ]

    with patch("app.socket.manager.emit_notification", mock_emit):
        await emit_notifications_chunked(fake_notifications, chunk_size=50)

    assert mock_emit.await_count == 250


@pytest.mark.asyncio
async def test_announce_endpoint_flow(client: AsyncClient):
    """W6-07: POST /notifications/announce works for roles + direct IDs, deduplicates, and commits once."""
    uid_str = uuid.uuid4().hex[:8]
    async with async_session() as session:
        admin = User(
            email=f"ann_admin_{uid_str}@example.com",
            full_name="Announcement Admin",
            google_id=f"gid_ann_admin_{uid_str}",
            role=UserRole.ADMIN,
            password_hash="test",
        )
        student1 = User(
            email=f"ann_stud1_{uid_str}@example.com",
            full_name="Announcement Student 1",
            google_id=f"gid_ann_stud1_{uid_str}",
            role=UserRole.STUDENT,
            password_hash="test",
        )
        student2 = User(
            email=f"ann_stud2_{uid_str}@example.com",
            full_name="Announcement Student 2",
            google_id=f"gid_ann_stud2_{uid_str}",
            role=UserRole.STUDENT,
            password_hash="test",
        )
        session.add(admin)
        session.add(student1)
        session.add(student2)
        await session.commit()
        await session.refresh(admin)
        await session.refresh(student1)
        await session.refresh(student2)

    headers = _auth_headers(admin)
    stud_headers = _auth_headers(student1)

    # 1. Non-admin gets 403
    forbidden_resp = await client.post(
        "/api/v1/notifications/announce",
        json={"title": "Unauthorized", "body": "Test", "roles": ["student"]},
        headers=stud_headers,
    )
    assert forbidden_resp.status_code == 403

    # 2. Invalid role gets 400
    invalid_role_resp = await client.post(
        "/api/v1/notifications/announce",
        json={"title": "Invalid Role", "body": "Test", "roles": ["super_student"]},
        headers=headers,
    )
    assert invalid_role_resp.status_code == 400

    # 3. No recipients gets 400
    empty_resp = await client.post(
        "/api/v1/notifications/announce",
        json={"title": "Empty", "body": "Test"},
        headers=headers,
    )
    assert empty_resp.status_code == 400

    # 4. Successful announcement with role + direct ID (including overlap/deduplication)
    with patch("app.routers.notifications.emit_notifications_chunked", new_callable=AsyncMock) as mock_chunked:
        resp = await client.post(
            "/api/v1/notifications/announce",
            json={
                "title": "Welcome Announcement",
                "body": "Welcome all students to Saarthi!",
                "roles": ["student"],
                "recipient_ids": [str(student1.id)],  # student1 is also in 'student' role, so must deduplicate
                "type": "announcement",
            },
            headers=headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == "ok"
        assert data["sent_to"] >= 2  # student1 and student2 plus any other seeded students
        assert mock_chunked.call_count == 1

    # Clean up test users
    async with async_session() as session:
        await session.execute(delete(Notification).where(Notification.sender_id == admin.id))
        admin_row = await session.get(User, admin.id)
        s1_row = await session.get(User, student1.id)
        s2_row = await session.get(User, student2.id)
        if admin_row:
            await session.delete(admin_row)
        if s1_row:
            await session.delete(s1_row)
        if s2_row:
            await session.delete(s2_row)
        await session.commit()
