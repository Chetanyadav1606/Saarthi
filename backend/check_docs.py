import asyncio
from app.database import async_session
from sqlalchemy import text

async def main():
    async with async_session() as session:
        res = await session.execute(text("SELECT id, original_filename, document_type, status FROM documents ORDER BY created_at DESC LIMIT 10"))
        docs = res.fetchall()
        for doc in docs:
            print(doc)

if __name__ == "__main__":
    asyncio.run(main())
