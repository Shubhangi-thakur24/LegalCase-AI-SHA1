import asyncio

from sqlalchemy import inspect

from backend.database.session import engine


async def check():
    async with engine.connect() as conn:
        def _check(sync_conn):
            columns = inspect(sync_conn).get_columns("case_access")
            print([column["name"] for column in columns])

        await conn.run_sync(_check)

    await engine.dispose()


asyncio.run(check())