import asyncio
import asyncpg

async def test():
    conn = await asyncpg.connect('postgresql://postgres:root@localhost:5432/saarthi')
    cols = await conn.fetch(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_name='documents' ORDER BY ordinal_position"
    )
    print("=== documents columns ===")
    for r in cols:
        print(f"  {r['column_name']}: {r['data_type']}")
    
    # Also check users table for any missing columns
    ucols = await conn.fetch(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name='users' ORDER BY ordinal_position"
    )
    print("\n=== users columns ===")
    print([r['column_name'] for r in ucols])
    
    await conn.close()

asyncio.run(test())
