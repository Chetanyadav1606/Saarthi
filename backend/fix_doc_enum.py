import asyncio
from app.database import async_session
from sqlalchemy import text

async def main():
    missing_values = [
        "WAITING_FOR_UPLOAD",
        "READY",
        "OCR_COMPLETED",
        "EXTRACTION_COMPLETED",
        "FAILED"
    ]
    async with async_session() as session:
        for val in missing_values:
            try:
                await session.execute(text(f"ALTER TYPE documentstatus ADD VALUE '{val}'"))
                print(f"Added {val}")
            except Exception as e:
                print(f"Failed adding {val}: {e}")
        await session.commit()
        
        # Verify
        res = await session.execute(text("SELECT enum_range(NULL::documentstatus)"))
        print("Updated documentstatus ENUM values:", res.scalar())

if __name__ == "__main__":
    asyncio.run(main())
