import asyncio
from sqlmodel import select
from app.database import async_session
from app.models.document import Document

async def check():
    async with async_session() as session:
        statement = select(Document).where(Document.filename.notin_(["aadhaar.jpg", "ssc_lc.pdf", "hsc_lc.pdf"]))
        result = await session.execute(statement)
        documents = result.scalars().all()
        print(f"Found {len(documents)} uploaded/processed documents.")
        for doc in documents:
            print("="*80)
            print(f"ID: {doc.id}")
            print(f"FILENAME: {doc.filename}")
            print(f"ORIGINAL FILENAME: {doc.original_filename}")
            print(f"DOCUMENT TYPE: {doc.document_type}")
            print(f"OCR CONFIDENCE: {doc.ocr_confidence}")
            print(f"OCR TEXT:\n{doc.ocr_text}")
            print(f"EXTRACTED FIELDS: {doc.extracted_fields}")
            print("="*80)

asyncio.run(check())
