"""
System Admin router — platform management, security, and monitoring.
Extremely restricted — hidden from normal UI.
"""

import uuid
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from sqlmodel import select, func, or_

from app.database import get_session, engine
from app.schemas.user import UserRead, UserUpdate
from app.middleware.auth import require_system_admin
from app.models.user import User, UserRole
from app.models.role import Role, Permission, UserRoleLink
from app.services.auth.rbac_service import (
    RoleChangeError,
    change_user_role,
    seed_default_roles,
    seed_permissions,
    seed_role_permissions,
)
from app.config import get_settings

router = APIRouter(prefix="/sysadmin", tags=["System Admin"])
settings = get_settings()


@router.get("/dashboard")
async def sysadmin_dashboard(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_system_admin),
):
    """System-level statistics and health overview."""
    total_users = (await session.execute(select(func.count(User.id)))).scalar() or 0
    total_roles = (await session.execute(select(func.count(Role.id)))).scalar() or 0
    total_permissions = (await session.execute(select(func.count(Permission.id)))).scalar() or 0

    db_status = "unknown"
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception:
        db_status = "disconnected"

    return {
        "users": {"total": total_users},
        "roles": {"total": total_roles},
        "permissions": {"total": total_permissions},
        "database": {"status": db_status},
        "app": {
            "name": settings.APP_NAME,
            "version": settings.VERSION,
            "environment": settings.APP_ENV,
        },
    }


@router.get("/users", response_model=list[UserRead])
async def list_all_users(
    role: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=255),
    skip: int = Query(default=0, ge=0),
    offset: Optional[int] = Query(default=None, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_system_admin),
):
    """List all users with full details (system admin only)."""
    effective_offset = offset if offset is not None else skip
    stmt = select(User)
    if role:
        stmt = stmt.where(User.role == role)
    if search:
        stmt = stmt.where(or_(User.full_name.ilike(f"%{search}%"), User.email.ilike(f"%{search}%")))
    stmt = stmt.order_by(User.created_at.desc()).offset(effective_offset).limit(limit)
    result = await session.execute(stmt)
    return [UserRead.model_validate(u) for u in result.scalars().all()]


@router.post("/users/{user_id}/role")
async def set_user_role(
    user_id: uuid.UUID,
    role_name: str,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_system_admin),
):
    """Change any user's role (system admin only)."""
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    try:
        await change_user_role(session, user, role_name, _admin)
    except RoleChangeError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    await session.commit()
    return {"message": f"User role updated to {role_name}", "user_id": str(user_id)}


@router.get("/roles", response_model=list)
async def list_roles(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_system_admin),
):
    """List all roles with user counts."""
    stmt = select(Role).order_by(Role.name)
    result = await session.execute(stmt)
    roles = result.scalars().all()

    counts = dict(
        (
            await session.execute(
                select(UserRoleLink.role_id, func.count(UserRoleLink.user_id)).group_by(
                    UserRoleLink.role_id
                )
            )
        ).all()
    )
    output = [
        {
            "id": str(role.id),
            "name": role.name,
            "description": role.description,
            "is_system": role.is_system,
            "user_count": counts.get(role.id, 0),
        }
        for role in roles
    ]
    return output


@router.post("/roles/seed")
async def seed_rbac(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_system_admin),
):
    """Re-seed all RBAC roles, permissions, and mappings."""
    await seed_default_roles(session)
    await seed_permissions(session)
    await seed_role_permissions(session)
    await session.commit()
    return {"message": "RBAC seeded successfully"}


@router.get("/audit")
async def get_audit_logs(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_system_admin),
):
    """Get system audit logs (newest first)."""
    from app.services.core.audit_service import audit_service
    from app.models.audit_log import AuditLog
    from sqlmodel import func as sql_func

    logs = await audit_service.get_logs(session, limit=limit, offset=skip)
    total = (
        await session.execute(select(sql_func.count(AuditLog.id)))
    ).scalar() or 0
    return {
        "logs": [
            {
                "id": str(entry.id),
                "user": entry.user_email,
                "action": entry.action,
                "resource": entry.resource,
                "resource_id": entry.resource_id,
                "details": entry.details,
                "time": entry.created_at.isoformat() if entry.created_at else None,
                "status": "success" if entry.success else "error",
            }
            for entry in logs
        ],
        "total": total,
    }


@router.get("/config")
async def get_system_config(
    _admin: User = Depends(require_system_admin),
):
    """View system configuration (sanitized — no secrets)."""
    return {
        "app": {
            "name": settings.APP_NAME,
            "version": settings.VERSION,
            "environment": settings.APP_ENV,
            "debug": settings.DEBUG,
        },
        "features": {
            "admin_dashboard": settings.ENABLE_ADMIN_DASHBOARD,
            "document_verification": settings.ENABLE_DOCUMENT_VERIFICATION,
            "rag_search": settings.ENABLE_RAG_SEARCH,
            "escalation_agent": settings.ENABLE_ESCALATION_AGENT,
            "vector_db": settings.ENABLE_VECTOR_DB,
        },
        "limits": {
            "max_upload_mb": settings.MAX_UPLOAD_SIZE_MB,
            "jwt_expiry_minutes": settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
        },
    }


@router.delete("/users/{user_id}", status_code=204)
async def sysadmin_delete_user(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_system_admin),
):
    """Delete a user account (system admin only). Irreversible."""
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == UserRole.SYSTEM_ADMIN:
        raise HTTPException(status_code=403, detail="Cannot delete system admin accounts")
    deleted_email = user.email
    from app.services.core.audit_service import audit_service
    await audit_service.log(
        session, action="user.deleted", resource="users",
        user_id=_admin.id, user_email=_admin.email,
        resource_id=str(user_id),
        details={"email": deleted_email},
    )
    from app.models.notification import Notification
    from sqlalchemy import delete as sql_delete, update as sql_update, or_ as sql_or

    await session.execute(
        sql_update(User).where(User.mentor_id == user_id).values(mentor_id=None)
    )
    await session.execute(
        sql_delete(Notification).where(
            sql_or(
                Notification.recipient_id == user_id,
                Notification.sender_id == user_id,
            )
        )
    )
    await session.delete(user)
    await session.commit()
    return None


@router.patch("/users/{user_id}", response_model=UserRead)
async def sysadmin_update_user(
    user_id: uuid.UUID,
    update: UserUpdate,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_system_admin),
):
    """Update any user's profile (system admin only)."""
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    update_data = update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(user, key, value)
    user.updated_at = datetime.utcnow()
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return UserRead.model_validate(user)


@router.post("/sentry-test")
async def sysadmin_sentry_test(
    _admin: User = Depends(require_system_admin),
):
    """Trigger a test event to verify Sentry integration (system admin only)."""
    from app.services.core.sentry_service import capture_test_event
    return capture_test_event(user_email=_admin.email)
