import asyncio
from sqlmodel import select
from app.database import async_session
from app.models.document import Document

async def test():
    async with async_session() as session:
        try:
            print("Querying documents using SQLModel...")
            statement = select(Document)
            result = await session.execute(statement)
            documents = result.scalars().all()
            print(f"Successfully retrieved {len(documents)} documents.")
            for doc in documents:
                print(f"  ID: {doc.id}, Filename: {doc.filename}, Type: {doc.document_type}, Status: {doc.status}")
        except Exception as e:
            print(f"Error querying documents: {e}")

asyncio.run(test())
