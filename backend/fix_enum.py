import asyncio
from app.database import engine
from sqlalchemy import text

async def fix():
    async with engine.connect() as conn:
        await conn.execute(text("ALTER TYPE admissionstatus ADD VALUE IF NOT EXISTS 'not_applied'"))
        await conn.execute(text("ALTER TYPE admissionstatus ADD VALUE IF NOT EXISTS 'applied'"))
        await conn.execute(text("ALTER TYPE admissionstatus ADD VALUE IF NOT EXISTS 'documents_uploaded'"))
        await conn.execute(text("ALTER TYPE admissionstatus ADD VALUE IF NOT EXISTS 'documents_verified'"))
        await conn.execute(text("ALTER TYPE admissionstatus ADD VALUE IF NOT EXISTS 'approved'"))
        await conn.execute(text("ALTER TYPE admissionstatus ADD VALUE IF NOT EXISTS 'rejected'"))
        await conn.execute(text("ALTER TYPE admissionstatus ADD VALUE IF NOT EXISTS 'enrolled'"))
        await conn.commit()
        print("Enum values added successfully")

asyncio.run(fix())
