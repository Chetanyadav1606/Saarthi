import asyncio
from app.database import engine
from sqlalchemy import text

async def check():
    async with engine.connect() as conn:
        result = await conn.execute(text("""
            SELECT t.typname, e.enumlabel
            FROM pg_type t
            JOIN pg_enum e ON t.oid = e.enumtypid
            WHERE t.typname = 'admissionstatus'
            ORDER BY e.enumsortorder
        """))
        rows = result.fetchall()
        print("Enum values for admissionstatus:")
        for row in rows:
            print(f"  {row[1]}")
        
        # Check what's actually in the users table
        result2 = await conn.execute(text("""
            SELECT DISTINCT admission_status::text FROM users
        """))
        rows2 = result2.fetchall()
        print("\nDistinct values in users.admission_status:")
        for row in rows2:
            print(f"  {row[0]}")

asyncio.run(check())
