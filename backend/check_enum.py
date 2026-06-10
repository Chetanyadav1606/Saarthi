import asyncio
from app.database import async_session
from sqlalchemy import text

async def main():
    async with async_session() as session:
        try:
            await session.execute(text("ALTER TYPE knowledgecategory ADD VALUE 'DOCUMENT'"))
        except Exception as e:
            print(e)
        try:
            await session.execute(text("ALTER TYPE knowledgecategory ADD VALUE 'document'"))
        except Exception as e:
            print(e)
        try:
            await session.execute(text("ALTER TYPE knowledgecategory ADD VALUE 'admission'"))
        except Exception as e:
            print(e)
        try:
            await session.execute(text("ALTER TYPE knowledgecategory ADD VALUE 'fee'"))
        except Exception as e:
            print(e)
        try:
            await session.execute(text("ALTER TYPE knowledgecategory ADD VALUE 'hostel'"))
        except Exception as e:
            print(e)
        try:
            await session.execute(text("ALTER TYPE knowledgecategory ADD VALUE 'academic'"))
        except Exception as e:
            print(e)
        try:
            await session.execute(text("ALTER TYPE knowledgecategory ADD VALUE 'lms'"))
        except Exception as e:
            print(e)
        try:
            await session.execute(text("ALTER TYPE knowledgecategory ADD VALUE 'exam'"))
        except Exception as e:
            print(e)
        try:
            await session.execute(text("ALTER TYPE knowledgecategory ADD VALUE 'placement'"))
        except Exception as e:
            print(e)
        try:
            await session.execute(text("ALTER TYPE knowledgecategory ADD VALUE 'general'"))
        except Exception as e:
            print(e)
        await session.commit()
        
        # Print current values
        res = await session.execute(text("SELECT enum_range(NULL::knowledgecategory)"))
        print("Updated ENUM values:", res.scalar())

if __name__ == "__main__":
    asyncio.run(main())
