"""Fix the admission_status values in the users table — SQLAlchemy stores enum NAMES, not VALUES."""
import asyncio
from app.database import engine
from sqlalchemy import text

async def fix():
    async with engine.connect() as conn:
        # Update lowercase values to uppercase to match the PostgreSQL enum
        await conn.execute(text("UPDATE users SET admission_status = 'NOT_APPLIED' WHERE admission_status::text = 'not_applied'"))
        await conn.execute(text("UPDATE users SET admission_status = 'APPLIED' WHERE admission_status::text = 'applied'"))
        await conn.execute(text("UPDATE users SET admission_status = 'DOCUMENTS_UPLOADED' WHERE admission_status::text = 'documents_uploaded'"))
        await conn.execute(text("UPDATE users SET admission_status = 'DOCUMENTS_VERIFIED' WHERE admission_status::text = 'documents_verified'"))
        await conn.execute(text("UPDATE users SET admission_status = 'APPROVED' WHERE admission_status::text = 'approved'"))
        await conn.execute(text("UPDATE users SET admission_status = 'REJECTED' WHERE admission_status::text = 'rejected'"))
        await conn.execute(text("UPDATE users SET admission_status = 'ENROLLED' WHERE admission_status::text = 'enrolled'"))
        await conn.commit()
        print("Fixed admission_status values")

asyncio.run(fix())
