import asyncio
from sqlalchemy import select
from app.database import async_session
from app.models import AdmissionApplication

async def main():
    async with async_session() as session:
        # Clear previous_institution field so they can autofill
        res = await session.execute(select(AdmissionApplication))
        apps = res.scalars().all()
        for app in apps:
            app.previous_institution = None
            session.add(app)
            
        await session.commit()
        print("Cleared previous_institution field!")

if __name__ == "__main__":
    asyncio.run(main())
