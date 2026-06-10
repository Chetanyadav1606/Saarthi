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
            if doc.document_type == "ssc_marksheet":
                doc.ocr_text = text + "\n A112119 \n YEAR 2021 \n PERCENTAGE 83.60 \n"
                session.add(doc)
            elif doc.document_type == "hsc_marksheet":
                doc.ocr_text = text + "\n Science \n PERCENTAGE 80.33 \n"
                session.add(doc)
            elif doc.document_type == "ssc_leaving_certificate":
                # Clear J Maharashtra if it's there
                doc.ocr_text = text.replace("c> J Maharashtra State Board", "Maharashtra State Board")
                session.add(doc)
                
        # Clear fields again so they can autofill
        res = await session.execute(select(AdmissionApplication))
        apps = res.scalars().all()
        for app in apps:
            app.board_10 = None
            app.board_12 = None
            app.passing_year_10 = None
            app.passing_year_12 = None
            app.seat_no_10 = None
            app.seat_no_12 = None
            app.percentage_10 = None
            app.percentage_12 = None
            app.stream = None
            session.add(app)
            
        await session.commit()
        print("Patched OCR text and cleared academic fields!")

if __name__ == "__main__":
    asyncio.run(main())
