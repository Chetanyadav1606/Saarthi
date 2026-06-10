import asyncio
from sqlalchemy import select
from app.database import async_session
from app.models import AdmissionApplication

async def main():
    async with async_session() as session:
        result = await session.execute(select(AdmissionApplication))
        apps = result.scalars().all()
        for app in apps:
            app.board_10 = None
            app.board_12 = None
            app.passing_year_10 = None
            app.passing_year_12 = None
            app.seat_no_10 = None
            app.seat_no_12 = None
            app.percentage_10 = None
            app.percentage_12 = None
            session.add(app)
        await session.commit()
        print(f"Cleared academic fields for {len(apps)} applications.")

if __name__ == "__main__":
    asyncio.run(main())
