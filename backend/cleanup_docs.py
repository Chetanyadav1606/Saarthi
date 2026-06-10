import asyncio
from app.database import async_session
from sqlalchemy import text

async def main():
    async with async_session() as session:
        # Delete the dangling marksheet documents that failed during OCR
        await session.execute(text("DELETE FROM documents WHERE document_type IN ('ssc_marksheet', 'hsc_marksheet')"))
        await session.commit()
        print("Cleaned up dangling marksheet documents.")

if __name__ == "__main__":
    asyncio.run(main())
