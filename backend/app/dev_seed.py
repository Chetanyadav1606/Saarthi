"""
Development-only role and volume seed (P0-14, PLAN A-42 / §8.3).

Adds the staff personas that ``app.seed`` does not create (mentor,
coordinator, system admin) plus a deterministic volume fixture: students with
an admission application, onboarding tasks, 2-5 document rows and some
support tickets. It exists so the five-role matrix and ``perf_probe.py`` run
against realistic row counts.

Rules:
    * Refuses to run unless ``APP_ENV == "development"``.
    * Idempotent by email: missing accounts are created; existing personas only
      get their documented password reset (as ``app.seed`` does), and a
      persona email held by a different role aborts the run. Existing volume
      students are skipped. Re-running never duplicates rows.
    * Deterministic: the same ``--seed`` produces the same data.
    * Document rows are metadata only; no files are written to ``UPLOAD_DIR``,
      so file download routes return 404 for volume documents.

Usage:
    python -m app.dev_seed                      # personas + 500 students
    python -m app.dev_seed --students 50
    python -m app.dev_seed --reset              # delete volume students only
"""

import argparse
import asyncio
import random
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from sqlalchemy import delete
from sqlmodel import select

from app.config import get_settings
from app.database import async_session, init_db
from app.models.admission_application import AdmissionApplication
from app.models.audit_log import AuditLog
from app.models.document import Document, DocumentStatus
from app.models.notification import Notification
from app.models.role import Role, UserRoleLink
from app.models.task import OnboardingTask, TaskStatus, UserTask
from app.models.ticket import SupportTicket, TicketPriority, TicketStatus
from app.models.user import AdmissionStatus, OnboardingStage, User, UserRole
from app.services.auth.auth_service import hash_password
from app.services.auth.rbac_service import seed_default_roles

DEFAULT_DOMAIN = "saarthi.dev"
DEFAULT_STUDENTS = 500
VOLUME_PREFIX = "perf-student-"
VOLUME_PASSWORD = "Student@123"
EXTRA_MENTORS = 4  # persona mentor + 4 more share the volume students
BATCH_SIZE = 100

PROGRAMS = [
    "B.Tech Computer Engineering",
    "B.Tech Information Technology",
    "B.Tech Electronics & Telecommunication",
    "B.Tech Mechanical Engineering",
    "B.Tech Civil Engineering",
]

DOCUMENT_TYPES = [
    ("ssc_marksheet", "SSC Marksheet"),
    ("hsc_marksheet", "HSC Marksheet"),
    ("aadhaar", "Aadhaar Card"),
    ("photograph", "Photograph"),
    ("jee_scorecard", "JEE Scorecard"),
]

# Weighted so every dashboard bucket and the A-33 pending predicate has rows.
ADMISSION_WEIGHTS = [
    (AdmissionStatus.NOT_APPLIED, 10),
    (AdmissionStatus.APPLIED, 20),
    (AdmissionStatus.DOCUMENTS_UPLOADED, 30),
    (AdmissionStatus.DOCUMENTS_VERIFIED, 15),
    (AdmissionStatus.APPROVED, 10),
    (AdmissionStatus.REJECTED, 5),
    (AdmissionStatus.ENROLLED, 10),
]
DOCUMENT_WEIGHTS = [
    (DocumentStatus.UPLOADED, 20),
    (DocumentStatus.PROCESSING, 5),
    (DocumentStatus.EXTRACTION_COMPLETED, 35),
    (DocumentStatus.FAILED, 5),
    (DocumentStatus.VERIFIED, 25),
    (DocumentStatus.REJECTED, 10),
]
TASK_WEIGHTS = [
    (TaskStatus.PENDING, 45),
    (TaskStatus.IN_PROGRESS, 20),
    (TaskStatus.COMPLETED, 30),
    (TaskStatus.OVERDUE, 5),
]
TICKET_WEIGHTS = [
    (TicketStatus.OPEN, 35),
    (TicketStatus.ASSIGNED, 20),
    (TicketStatus.IN_PROGRESS, 20),
    (TicketStatus.RESOLVED, 15),
    (TicketStatus.CLOSED, 10),
]
TICKET_SUBJECTS = [
    "Document upload keeps failing",
    "Fee receipt not generated",
    "Hostel allotment query",
    "Name mismatch on marksheet",
    "Orientation schedule clarification",
]

STAGE_FOR_STATUS = {
    AdmissionStatus.NOT_APPLIED: OnboardingStage.PRE_ADMISSION,
    AdmissionStatus.APPLIED: OnboardingStage.PRE_ADMISSION,
    AdmissionStatus.DOCUMENTS_UPLOADED: OnboardingStage.DOCUMENTS,
    AdmissionStatus.DOCUMENTS_VERIFIED: OnboardingStage.FEE_PAYMENT,
    AdmissionStatus.APPROVED: OnboardingStage.FEE_PAYMENT,
    AdmissionStatus.REJECTED: OnboardingStage.PRE_ADMISSION,
    AdmissionStatus.ENROLLED: OnboardingStage.ORIENTATION,
}


class DevSeedRefused(RuntimeError):
    """Raised when the dev seed is invoked outside development."""


@dataclass(frozen=True)
class Persona:
    key: str
    local_part: str
    full_name: str
    password: str
    role: UserRole


PERSONAS = [
    Persona("mentor", "mentor", "Dev Mentor", "Mentor@123", UserRole.MENTOR),
    Persona(
        "coordinator", "coordinator", "Dev Coordinator", "Coord@123",
        UserRole.DEPARTMENT_COORDINATOR,
    ),
    Persona("sysadmin", "sysadmin", "Dev System Admin", "Sysadmin@123", UserRole.SYSTEM_ADMIN),
]


@dataclass
class SeedReport:
    personas_created: list[str] = field(default_factory=list)
    personas_existing: list[str] = field(default_factory=list)
    mentors: int = 0
    students_created: int = 0
    students_existing: int = 0
    applications: int = 0
    tasks: int = 0
    documents: int = 0
    tickets: int = 0

    def lines(self) -> list[str]:
        return [
            f"personas created: {', '.join(self.personas_created) or '-'}",
            f"personas existing: {', '.join(self.personas_existing) or '-'}",
            f"mentors sharing students: {self.mentors}",
            f"students created: {self.students_created} (existing: {self.students_existing})",
            f"applications: {self.applications}  tasks: {self.tasks}  "
            f"documents: {self.documents}  tickets: {self.tickets}",
        ]


def ensure_development() -> None:
    app_env = get_settings().APP_ENV
    if (app_env or "").strip().lower() != "development":
        raise DevSeedRefused(
            f"dev_seed only runs when APP_ENV=development (current: {app_env!r})"
        )


def _pick(rng: random.Random, weighted: list[tuple]) -> object:
    values, weights = zip(*weighted)
    return rng.choices(values, weights=weights, k=1)[0]


def _volume_email(index: int, domain: str) -> str:
    return f"{VOLUME_PREFIX}{index:04d}@{domain}"


async def _role_ids(session) -> dict[str, uuid.UUID]:
    await seed_default_roles(session)
    rows = (await session.execute(select(Role))).scalars().all()
    return {r.name: r.id for r in rows}


async def _ensure_staff(
    session, email: str, full_name: str, password_hash: str, role: UserRole,
    role_ids: dict[str, uuid.UUID],
) -> tuple[User, bool]:
    existing = (
        await session.execute(select(User).where(User.email == email))
    ).scalar_one_or_none()
    if existing:
        if existing.role != role:
            # Never repair a role here: role changes go through rbac_service.
            raise DevSeedRefused(
                f"{email} exists with role {existing.role.value}, expected {role.value}"
            )
        # Same convention as app.seed: keep the documented password valid.
        existing.hashed_password = password_hash
        if existing.role == UserRole.DEPARTMENT_COORDINATOR and not existing.department:
            existing.department = "Computer Engineering"
        session.add(existing)
        return existing, False
    # Bootstrapping accounts, not a role change: there is no system admin to
    # act through rbac_service.change_user_role yet (A-42). The columns and
    # the user_roles link are written together so guards and RBAC agree.
    user = User(
        email=email,
        full_name=full_name,
        google_id=f"dev-seed:{email}",
        hashed_password=password_hash,
        role=role,
        department="Computer Engineering" if role == UserRole.DEPARTMENT_COORDINATOR else None,
        is_system_admin=role == UserRole.SYSTEM_ADMIN,
        stage=OnboardingStage.COMPLETED,
    )
    session.add(user)
    await session.flush()
    session.add(UserRoleLink(user_id=user.id, role_id=role_ids[role.value]))
    return user, True


def _build_student_rows(
    rng: random.Random,
    index: int,
    domain: str,
    password_hash: str,
    mentor_id: uuid.UUID,
    student_role_id: uuid.UUID,
    mandatory_tasks: list[OnboardingTask],
    now: datetime,
) -> tuple[User, list]:
    status = _pick(rng, ADMISSION_WEIGHTS)
    program = rng.choice(PROGRAMS)
    created = now - timedelta(days=rng.randint(0, 90), minutes=rng.randint(0, 1440))
    email = _volume_email(index, domain)
    user = User(
        email=email,
        full_name=f"Perf Student {index:04d}",
        google_id=f"dev-seed:{email}",
        hashed_password=password_hash,
        role=UserRole.STUDENT,
        admission_status=status,
        stage=STAGE_FOR_STATUS[status],
        department=program,
        mentor_id=mentor_id,
        fee_quota=rng.choice(["merit", "management"]),
        created_at=created,
        updated_at=created,
    )
    children: list = [UserRoleLink(user_id=user.id, role_id=student_role_id)]

    if status != AdmissionStatus.NOT_APPLIED:
        children.append(AdmissionApplication(
            user_id=user.id,
            full_name=user.full_name,
            email=email,
            phone=f"9{rng.randint(100000000, 999999999)}",
            program_choice=program,
            city=rng.choice(["Pune", "Mumbai", "Nagpur", "Nashik", "Aurangabad"]),
            state="Maharashtra",
            country="India",
            percentage_10=f"{rng.uniform(60, 98):.2f}",
            percentage_12=f"{rng.uniform(55, 97):.2f}",
            pipeline_percent=rng.choice([20, 40, 60, 80, 100]),
            updated_at=created,
        ))

    for task in mandatory_tasks:
        task_status = _pick(rng, TASK_WEIGHTS)
        children.append(UserTask(
            user_id=user.id,
            task_id=task.id,
            status=task_status,
            completed_at=created + timedelta(days=1) if task_status == TaskStatus.COMPLETED else None,
            created_at=created,
            updated_at=created,
        ))

    if status != AdmissionStatus.NOT_APPLIED:
        for doc_type, display in rng.sample(DOCUMENT_TYPES, rng.randint(2, 5)):
            doc_status = _pick(rng, DOCUMENT_WEIGHTS)
            stored = f"{uuid.uuid4().hex}.pdf"
            children.append(Document(
                user_id=user.id,
                filename=stored,
                original_filename=f"{doc_type}.pdf",
                file_path=f"dev-seed/{stored}",
                file_type="application/pdf",
                file_size_bytes=rng.randint(80_000, 2_000_000),
                file_hash=uuid.uuid4().hex + uuid.uuid4().hex,
                document_type=doc_type,
                document_type_display=display,
                classification_confidence=round(rng.uniform(0.7, 0.99), 2),
                status=doc_status,
                ocr_confidence=round(rng.uniform(0.6, 0.98), 2),
                ocr_engine="PyMuPDF text layer",
                rejection_reason="Image is blurry" if doc_status == DocumentStatus.REJECTED else None,
                created_at=created + timedelta(hours=rng.randint(1, 72)),
            ))

    if rng.random() < 0.35:
        ticket_status = _pick(rng, TICKET_WEIGHTS)
        children.append(SupportTicket(
            user_id=user.id,
            subject=rng.choice(TICKET_SUBJECTS),
            description="Seeded by app.dev_seed for volume testing.",
            priority=rng.choice(list(TicketPriority)),
            status=ticket_status,
            department=program,
            resolved_at=now if ticket_status in (TicketStatus.RESOLVED, TicketStatus.CLOSED) else None,
            created_at=created,
            updated_at=created,
        ))
    return user, children


async def seed_dev(
    students: int = DEFAULT_STUDENTS,
    domain: str = DEFAULT_DOMAIN,
    seed: int = 42,
    session_factory=async_session,
) -> SeedReport:
    """Create personas and volume students. Safe to re-run."""
    ensure_development()
    rng = random.Random(seed)
    report = SeedReport()
    now = datetime.utcnow()

    async with session_factory() as session:
        role_ids = await _role_ids(session)

        mentors: list[User] = []
        for persona in PERSONAS:
            user, created = await _ensure_staff(
                session,
                f"{persona.local_part}@{domain}",
                persona.full_name,
                hash_password(persona.password),
                persona.role,
                role_ids,
            )
            (report.personas_created if created else report.personas_existing).append(persona.key)
            if persona.role == UserRole.MENTOR:
                mentors.append(user)

        mentor_hash = hash_password("Mentor@123")
        for i in range(1, EXTRA_MENTORS + 1):
            user, _ = await _ensure_staff(
                session, f"perf-mentor-{i:02d}@{domain}", f"Perf Mentor {i:02d}",
                mentor_hash, UserRole.MENTOR, role_ids,
            )
            mentors.append(user)
        report.mentors = len(mentors)
        await session.commit()

        tasks = (
            await session.execute(
                select(OnboardingTask)
                .where(OnboardingTask.is_mandatory.is_(True))
                .order_by(OnboardingTask.sort_order)
            )
        ).scalars().all()

        emails = [_volume_email(i, domain) for i in range(1, students + 1)]
        existing = set()
        for start in range(0, len(emails), 1000):
            chunk = emails[start:start + 1000]
            existing.update(
                (await session.execute(select(User.email).where(User.email.in_(chunk)))).scalars().all()
            )
        report.students_existing = len(existing)

        # One bcrypt hash shared by every volume student keeps the seed fast.
        password_hash = hash_password(VOLUME_PASSWORD)
        pending_users: list[User] = []
        pending_children: list = []
        for index, email in enumerate(emails, start=1):
            # Always draw, so a partially seeded DB yields the same rows as a fresh one.
            user, children = _build_student_rows(
                rng, index, domain, password_hash,
                mentors[(index - 1) % len(mentors)].id,
                role_ids[UserRole.STUDENT.value], tasks, now,
            )
            if email in existing:
                continue
            pending_users.append(user)
            pending_children.extend(children)
            report.students_created += 1
            for child in children:
                if isinstance(child, AdmissionApplication):
                    report.applications += 1
                elif isinstance(child, UserTask):
                    report.tasks += 1
                elif isinstance(child, Document):
                    report.documents += 1
                elif isinstance(child, SupportTicket):
                    report.tickets += 1
            if len(pending_users) >= BATCH_SIZE:
                await _flush_batch(session, pending_users, pending_children)
                pending_users, pending_children = [], []
        if pending_users:
            await _flush_batch(session, pending_users, pending_children)
        await session.commit()
    return report


async def _flush_batch(session, users: list[User], children: list) -> None:
    session.add_all(users)
    await session.flush()
    session.add_all(children)
    await session.flush()


async def reset_volume(domain: str = DEFAULT_DOMAIN, session_factory=async_session) -> int:
    """Delete volume students and their rows. Personas are kept."""
    ensure_development()
    async with session_factory() as session:
        ids = (
            await session.execute(
                select(User.id).where(
                    User.email.like(f"{VOLUME_PREFIX}%@{domain}"),
                    User.role == UserRole.STUDENT,
                )
            )
        ).scalars().all()
        if not ids:
            return 0
        for model, column in (
            (Document, Document.user_id),
            (UserTask, UserTask.user_id),
            (SupportTicket, SupportTicket.user_id),
            (AdmissionApplication, AdmissionApplication.user_id),
            (Notification, Notification.recipient_id),
            (AuditLog, AuditLog.user_id),
            (UserRoleLink, UserRoleLink.user_id),
        ):
            await session.execute(delete(model).where(column.in_(ids)))
        await session.execute(delete(User).where(User.id.in_(ids)))
        await session.commit()
        return len(ids)


async def _main(args: argparse.Namespace) -> int:
    try:
        ensure_development()
    except DevSeedRefused as exc:
        print(f"[REFUSED] {exc}")
        return 2
    await init_db()
    if args.reset:
        removed = await reset_volume(args.domain)
        print(f"[SUCCESS] Removed {removed} volume students")
        return 0
    report = await seed_dev(students=args.students, domain=args.domain, seed=args.seed)
    for line in report.lines():
        print(f"[DEV-SEED] {line}")
    print("[DEV-SEED] Personas: mentor@ / Mentor@123, coordinator@ / Coord@123, "
          f"sysadmin@ / Sysadmin@123 (domain {args.domain}); "
          f"volume students use {VOLUME_PASSWORD}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Development-only role + volume seed")
    parser.add_argument("--students", type=int, default=DEFAULT_STUDENTS)
    parser.add_argument("--domain", default=DEFAULT_DOMAIN)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--reset", action="store_true", help="Delete volume students only")
    sys.exit(asyncio.run(_main(parser.parse_args())))


if __name__ == "__main__":
    main()
