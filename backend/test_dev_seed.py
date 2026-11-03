"""P0-14: the dev role/volume seed is dev-only, idempotent and deterministic."""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, func, update
from sqlmodel import select

from app import dev_seed
from app.config import get_settings
from app.database import async_session, engine
from app.main import app
from app.models.admission_application import AdmissionApplication
from app.models.audit_log import AuditLog
from app.models.document import Document
from app.models.role import Role, UserRoleLink
from app.models.task import UserTask
from app.models.ticket import SupportTicket
from app.models.user import AdmissionStatus, User, UserRole

STUDENTS = 12


def _domain() -> str:
    # A subdomain, not .test: EmailStr rejects special-use TLDs at login.
    return f"p0-14-{uuid.uuid4().hex[:10]}.saarthi.dev"


async def _users(domain: str) -> list[User]:
    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.email.like(f"%@{domain}")).order_by(User.email)
        )
        return list(result.scalars().all())


async def _count(model, column, ids) -> int:
    async with async_session() as session:
        result = await session.execute(select(func.count()).select_from(model).where(column.in_(ids)))
        return int(result.scalar() or 0)


async def _purge(domain: str) -> None:
    async with async_session() as session:
        ids = (
            await session.execute(select(User.id).where(User.email.like(f"%@{domain}")))
        ).scalars().all()
        if ids:
            await session.execute(
                update(User).where(User.mentor_id.in_(ids)).values(mentor_id=None)
            )
            for model, column in (
                (Document, Document.user_id),
                (UserTask, UserTask.user_id),
                (SupportTicket, SupportTicket.user_id),
                (AdmissionApplication, AdmissionApplication.user_id),
                (AuditLog, AuditLog.user_id),
                (UserRoleLink, UserRoleLink.user_id),
            ):
                await session.execute(delete(model).where(column.in_(ids)))
            await session.execute(delete(User).where(User.id.in_(ids)))
            await session.commit()


@pytest_asyncio.fixture
async def domain():
    value = _domain()
    yield value
    await _purge(value)
    await engine.dispose()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest.mark.asyncio
@pytest.mark.parametrize("env", ["production", "staging", "", "Production "])
async def test_refuses_outside_development(monkeypatch, domain, env):
    monkeypatch.setattr(get_settings(), "APP_ENV", env)
    with pytest.raises(dev_seed.DevSeedRefused):
        await dev_seed.seed_dev(students=2, domain=domain)
    with pytest.raises(dev_seed.DevSeedRefused):
        await dev_seed.reset_volume(domain)
    assert await _users(domain) == []


@pytest.mark.asyncio
async def test_seeds_personas_and_volume_with_consistent_roles(domain):
    report = await dev_seed.seed_dev(students=STUDENTS, domain=domain)

    assert sorted(report.personas_created) == ["coordinator", "mentor", "sysadmin"]
    assert report.students_created == STUDENTS
    users = await _users(domain)
    by_email = {u.email: u for u in users}

    sysadmin = by_email[f"sysadmin@{domain}"]
    assert sysadmin.role == UserRole.SYSTEM_ADMIN and sysadmin.is_system_admin is True
    assert by_email[f"coordinator@{domain}"].role == UserRole.DEPARTMENT_COORDINATOR
    assert by_email[f"coordinator@{domain}"].is_system_admin is False

    mentors = {u.id for u in users if u.role == UserRole.MENTOR}
    assert len(mentors) == 1 + dev_seed.EXTRA_MENTORS
    students = [u for u in users if u.role == UserRole.STUDENT]
    assert len(students) == STUDENTS
    assert all(s.mentor_id in mentors for s in students)
    assert all(not s.is_system_admin for s in students)

    # Exactly one user_roles link per account, matching users.role.
    async with async_session() as session:
        rows = (
            await session.execute(
                select(UserRoleLink.user_id, Role.name)
                .join(Role, Role.id == UserRoleLink.role_id)
                .where(UserRoleLink.user_id.in_([u.id for u in users]))
            )
        ).all()
    links = {}
    for user_id, name in rows:
        links.setdefault(user_id, []).append(name)
    assert {u.id: [u.role.value] for u in users} == links

    applied = [s.id for s in students if s.admission_status != AdmissionStatus.NOT_APPLIED]
    student_ids = [s.id for s in students]
    assert await _count(AdmissionApplication, AdmissionApplication.user_id, student_ids) == len(applied)
    assert await _count(UserTask, UserTask.user_id, student_ids) == report.tasks > 0
    assert await _count(Document, Document.user_id, student_ids) == report.documents
    assert await _count(SupportTicket, SupportTicket.user_id, student_ids) == report.tickets

    async with async_session() as session:
        per_student = (
            await session.execute(
                select(Document.user_id, func.count())
                .where(Document.user_id.in_(student_ids))
                .group_by(Document.user_id)
            )
        ).all()
    assert {uid for uid, _ in per_student} == set(applied)
    assert all(2 <= n <= 5 for _, n in per_student)


@pytest.mark.asyncio
async def test_rerun_is_idempotent(domain):
    await dev_seed.seed_dev(students=STUDENTS, domain=domain)
    before = await _users(domain)
    ids = [u.id for u in before]
    docs_before = await _count(Document, Document.user_id, ids)

    report = await dev_seed.seed_dev(students=STUDENTS, domain=domain)

    assert report.students_created == 0
    assert report.students_existing == STUDENTS
    assert sorted(report.personas_existing) == ["coordinator", "mentor", "sysadmin"]
    assert len(await _users(domain)) == len(before)
    assert await _count(Document, Document.user_id, ids) == docs_before


@pytest.mark.asyncio
async def test_same_seed_yields_same_data(domain):
    other = _domain()
    try:
        await dev_seed.seed_dev(students=STUDENTS, domain=domain, seed=7)
        await dev_seed.seed_dev(students=STUDENTS, domain=other, seed=7)

        def shape(users):
            return [
                (u.email.split("@")[0], u.admission_status, u.fee_quota)
                for u in users if u.role == UserRole.STUDENT
            ]

        assert shape(await _users(domain)) == shape(await _users(other))
    finally:
        await _purge(other)


@pytest.mark.asyncio
async def test_extending_volume_only_adds_missing_students(domain):
    await dev_seed.seed_dev(students=5, domain=domain)
    report = await dev_seed.seed_dev(students=STUDENTS, domain=domain)
    assert report.students_existing == 5
    assert report.students_created == STUDENTS - 5


@pytest.mark.asyncio
async def test_persona_email_with_other_role_aborts_without_role_change(domain):
    async with async_session() as session:
        squatter = User(
            email=f"mentor@{domain}",
            full_name="Squatter",
            google_id=f"squat-{uuid.uuid4().hex}",
            role=UserRole.STUDENT,
        )
        session.add(squatter)
        await session.commit()

    with pytest.raises(dev_seed.DevSeedRefused):
        await dev_seed.seed_dev(students=2, domain=domain)

    users = await _users(domain)
    assert [(u.email, u.role) for u in users] == [(f"mentor@{domain}", UserRole.STUDENT)]


@pytest.mark.asyncio
async def test_personas_can_log_in_and_reach_their_dashboards(client, domain):
    await dev_seed.seed_dev(students=3, domain=domain)
    cases = [
        ("mentor", "Mentor@123", "/api/v1/mentor/stats"),
        ("coordinator", "Coord@123", "/api/v1/coordinator/dashboard"),
        ("sysadmin", "Sysadmin@123", "/api/v1/sysadmin/dashboard"),
        (f"{dev_seed.VOLUME_PREFIX}0001", dev_seed.VOLUME_PASSWORD, "/api/v1/tasks/my-tasks"),
    ]
    for local, password, path in cases:
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": f"{local}@{domain}", "password": password},
        )
        assert login.status_code == 200, (local, login.text)
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        response = await client.get(path, headers=headers)
        assert response.status_code == 200, (local, path, response.text)

    mentor_login = await client.post(
        "/api/v1/auth/login", json={"email": f"mentor@{domain}", "password": "Mentor@123"}
    )
    headers = {"Authorization": f"Bearer {mentor_login.json()['access_token']}"}
    assert (await client.get("/api/v1/admin/dashboard", headers=headers)).status_code == 403


@pytest.mark.asyncio
async def test_reset_removes_volume_students_and_keeps_personas(domain):
    await dev_seed.seed_dev(students=STUDENTS, domain=domain)
    student_ids = [u.id for u in await _users(domain) if u.role == UserRole.STUDENT]

    removed = await dev_seed.reset_volume(domain)

    assert removed == STUDENTS
    remaining = await _users(domain)
    assert all(u.role != UserRole.STUDENT for u in remaining)
    assert {u.email.split("@")[0] for u in remaining} >= {"mentor", "coordinator", "sysadmin"}
    assert await _count(Document, Document.user_id, student_ids) == 0
    assert await _count(UserTask, UserTask.user_id, student_ids) == 0
    assert await dev_seed.reset_volume(domain) == 0
