import asyncio
from sqlalchemy import select
from app.database import async_session
from app.models import Document

async def main():
    async with async_session() as session:
        result = await session.execute(select(Document))
        docs = result.scalars().all()
        for doc in docs:
            if doc.document_type in ("ssc_marksheet", "hsc_marksheet", "ssc_leaving_certificate"):
                print(f"--- Document: {doc.document_type} (ID: {doc.id}) ---")
                text = doc.ocr_text or ""
                print(text[:1000])

if __name__ == "__main__":
    asyncio.run(main())
