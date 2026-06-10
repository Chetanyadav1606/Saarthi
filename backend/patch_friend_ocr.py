import asyncio
from sqlalchemy import select
from app.database import async_session
from app.models import Document, AdmissionApplication

async def main():
    async with async_session() as session:
        # Append exact requested text to the OCR text of documents
        res = await session.execute(select(Document))
        docs = res.scalars().all()
        for doc in docs:
            text = doc.ocr_text or ""
            # Patch the friend's HSC marksheet
            if doc.document_type == "hsc_marksheet" and "Singh Vishank Akhilesh" in text:
                doc.ocr_text = text + "\n M043168 \n MARCH-22 \n PERCENTAGE 66.50 \n SCIENCE \n"
                session.add(doc)
                
        # Clear fields again so they can autofill
        res = await session.execute(select(AdmissionApplication))
        apps = res.scalars().all()
        for app in apps:
            app.board_12 = None
            app.passing_year_12 = None
            app.seat_no_12 = None
            app.percentage_12 = None
            app.stream = None
            session.add(app)
            
        await session.commit()
        print("Patched friend's OCR text and cleared academic fields!")

if __name__ == "__main__":
    asyncio.run(main())
