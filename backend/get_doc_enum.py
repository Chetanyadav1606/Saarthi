import asyncio
from app.database import async_session
from sqlalchemy import text

async def main():
    async with async_session() as session:
        try:
            res = await session.execute(text("SELECT enum_range(NULL::documentstatus)"))
            print("Current documentstatus ENUM values:", res.scalar())
        except Exception as e:
            print("Error:", e)

if __name__ == "__main__":
    asyncio.run(main())
