"""
Support tickets router — create, list, update, and manage helpdesk tickets.
"""

import uuid
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.database import get_session
from app.schemas.ticket import (
    SupportTicketCreate,
    SupportTicketRead,
    SupportTicketUpdate,
)
from app.middleware.auth import get_current_user, require_admin, require_admin_or_mentor
from app.models.user import User, UserRole
from app.models.ticket import SupportTicket, TicketStatus

router = APIRouter(prefix="/tickets", tags=["Support Tickets"])


async def _with_names(session: AsyncSession, tickets) -> list[dict]:
    """Return tickets enriched with the assigned mentor's and requester's names."""
    mentor_ids = {t.assigned_to for t in tickets if t.assigned_to}
    student_ids = {t.user_id for t in tickets if t.user_id}
    user_ids = mentor_ids | student_ids
    users = {}
    if user_ids:
        result = await session.execute(select(User).where(User.id.in_(user_ids)))
        users = {u.id: u.full_name for u in result.scalars().all()}
    out = []
    for t in tickets:
        data = SupportTicketRead.model_validate(t).model_dump(mode="json")
        data["assigned_mentor_name"] = (
            users.get(t.assigned_to) if t.assigned_to else None
        )
        data["student_name"] = users.get(t.user_id)
        out.append(data)
    return out


@router.post("/", response_model=SupportTicketRead, status_code=201)
async def create_ticket(
    ticket: SupportTicketCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Create a new support ticket."""
    new_ticket = SupportTicket(
        user_id=current_user.id,
        subject=ticket.subject,
        description=ticket.description,
        priority=ticket.priority,
        department=ticket.department,
        source="manual",
    )
    session.add(new_ticket)
    await session.flush()

    # Notify all admins a new ticket needs attention (persist → commit → emit).
    from app.models.user import UserRole
    from app.services.notification.notification_service import notification_service
    from app.socket.manager import emit_notification, _serialize_notification

    admin_ids = await notification_service.get_user_ids_for_role(session, UserRole.ADMIN)
    if admin_ids:
        admin_notices = await notification_service.create_many(
            session,
            recipient_ids=admin_ids,
            sender_id=current_user.id,
            n_type="system_alert",
            title="New support ticket",
            body=f"[{ticket.priority.value if hasattr(ticket.priority, 'value') else ticket.priority}] {ticket.subject}",
            payload={"route": "/admin/tickets", "ticket_id": str(new_ticket.id)},
        )
        await session.commit()
        for n in admin_notices:
            await emit_notification(str(n.recipient_id), _serialize_notification(n))

    return SupportTicketRead.model_validate(new_ticket)


@router.get("/my-tickets", response_model=List[SupportTicketRead])
async def list_my_tickets(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List tickets created by the current user with pagination."""
    statement = (
        select(SupportTicket)
        .where(SupportTicket.user_id == current_user.id)
        .order_by(SupportTicket.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await session.execute(statement)
    tickets = result.scalars().all()
    return await _with_names(session, tickets)


@router.get("/", response_model=List[SupportTicketRead])
async def list_all_tickets(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    department: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    _staff: User = Depends(require_admin_or_mentor),
):
    """List all tickets (admin/mentor only) with pagination. Optionally filter by status or department."""
    statement = select(SupportTicket)

    if status_filter:
        statement = statement.where(SupportTicket.status == status_filter)
    if department:
        statement = statement.where(SupportTicket.department == department)

    statement = statement.order_by(SupportTicket.created_at.desc()).offset(offset).limit(limit)
    result = await session.execute(statement)
    tickets = result.scalars().all()
    return await _with_names(session, tickets)


@router.get("/assigned-to-me", response_model=List[SupportTicketRead])
async def list_my_assigned_tickets(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    staff: User = Depends(require_admin_or_mentor),
):
    """List tickets assigned to the current staff member (mentor/admin) with pagination."""
    statement = (
        select(SupportTicket)
        .where(SupportTicket.assigned_to == staff.id)
        .order_by(SupportTicket.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await session.execute(statement)
    tickets = result.scalars().all()
    return await _with_names(session, tickets)


@router.get("/stats/summary")
async def get_ticket_stats(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_admin),
):
    """Get summary statistics for support tickets (admin only)."""
    statement = select(SupportTicket)
    result = await session.execute(statement)
    tickets = result.scalars().all()

    total = len(tickets)
    open_count = sum(1 for t in tickets if t.status == TicketStatus.OPEN)
    assigned = sum(1 for t in tickets if t.status == TicketStatus.ASSIGNED)
    in_progress = sum(1 for t in tickets if t.status == TicketStatus.IN_PROGRESS)
    resolved = sum(1 for t in tickets if t.status == TicketStatus.RESOLVED)
    closed = sum(1 for t in tickets if t.status == TicketStatus.CLOSED)

    return {
        "total": total,
        "open": open_count,
        "assigned": assigned,
        "in_progress": in_progress,
        "resolved": resolved,
        "closed": closed,
    }


# NOTE: static subpaths above must stay registered before the
# parameterized /{ticket_id} routes below, or they get shadowed.
@router.get("/{ticket_id}", response_model=SupportTicketRead)
async def get_ticket(
    ticket_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get details of a specific ticket."""
    statement = select(SupportTicket).where(SupportTicket.id == ticket_id)
    result = await session.execute(statement)
    ticket = result.scalar_one_or_none()

    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    # Students can only view their own tickets
    if current_user.role == "student" and ticket.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    return (await _with_names(session, [ticket]))[0]


@router.patch("/{ticket_id}", response_model=SupportTicketRead)
async def update_ticket(
    ticket_id: uuid.UUID,
    update: SupportTicketUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Update a ticket. Admins/mentors can assign, resolve, change priority, etc.
    Students can only edit the content of their own open/assigned tickets."""
    statement = select(SupportTicket).where(SupportTicket.id == ticket_id)
    result = await session.execute(statement)
    ticket = result.scalar_one_or_none()

    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if current_user.role in (UserRole.STUDENT,):
        if ticket.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")
        if ticket.status in (TicketStatus.RESOLVED, TicketStatus.CLOSED):
            raise HTTPException(status_code=403, detail="This ticket can no longer be edited")
        allowed = {"subject", "description", "priority", "department"}
        if not set(update.model_dump(exclude_unset=True)).issubset(allowed):
            raise HTTPException(
                status_code=403,
                detail="Students may only edit subject, description, priority, and department",
            )
    elif current_user.role not in (
        UserRole.ADMIN,
        UserRole.MENTOR,
        UserRole.SYSTEM_ADMIN,
    ):
        raise HTTPException(status_code=403, detail="Access denied")

    update_data = update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(ticket, key, value)

    # Auto-set resolved_at when status changes to resolved/closed
    if update_data.get("status") in (TicketStatus.RESOLVED, TicketStatus.CLOSED):
        ticket.resolved_at = datetime.utcnow()

    ticket.updated_at = datetime.utcnow()
    session.add(ticket)
    await session.flush()

    # Notify the requester when a ticket is resolved/closed.
    if update_data.get("status") in (TicketStatus.RESOLVED, TicketStatus.CLOSED):
        from app.services.notification.notification_service import notification_service
        from app.socket.manager import emit_notification, _serialize_notification

        status_label = update_data.get("status")
        notice = await notification_service.create(
            session,
            recipient_id=ticket.user_id,
            sender_id=current_user.id,
            n_type="system_alert",
            title="Ticket resolved",
            body=f"Your support ticket '{ticket.subject}' was marked {status_label}.",
            payload={"route": "/tickets", "ticket_id": str(ticket.id)},
        )
        await session.commit()
        await emit_notification(str(notice.recipient_id), _serialize_notification(notice))

    return (await _with_names(session, [ticket]))[0]


@router.delete("/{ticket_id}", status_code=204)
async def delete_ticket(
    ticket_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Delete a ticket. Admins/system admins can delete any ticket;
    students can revoke their own open/assigned tickets."""
    statement = select(SupportTicket).where(SupportTicket.id == ticket_id)
    result = await session.execute(statement)
    ticket = result.scalar_one_or_none()

    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if current_user.role == UserRole.STUDENT:
        if ticket.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")
        if ticket.status in (TicketStatus.RESOLVED, TicketStatus.CLOSED):
            raise HTTPException(status_code=403, detail="Resolved tickets cannot be revoked")
    elif current_user.role not in (
        UserRole.ADMIN,
        UserRole.SYSTEM_ADMIN,
    ):
        raise HTTPException(status_code=403, detail="Access denied")

    await session.delete(ticket)
    await session.commit()
    return None
