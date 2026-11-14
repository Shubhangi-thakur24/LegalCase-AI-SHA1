
from functools import lru_cache
from typing import Any, cast

from neo4j import AsyncDriver, AsyncGraphDatabase

from backend.core.config import get_settings


@lru_cache(maxsize=1)
def get_neo4j_driver() -> AsyncDriver:
    settings = cast(Any, get_settings())

    if not settings.neo4j_password:
        raise RuntimeError("Neo4j password is not configured.")

    return AsyncGraphDatabase.driver(
        settings.neo4j_uri,
        auth=(
            settings.neo4j_username,
            settings.neo4j_password,
        ),
        max_connection_pool_size=5,
        connection_timeout=5.0,
    )


async def verify_neo4j_connection() -> dict:
    settings = cast(Any, get_settings())
    driver = get_neo4j_driver()

    await driver.verify_connectivity()

    async with driver.session(
        database=settings.neo4j_database
    ) as session:
        result = await session.run(
            "RETURN 1 AS connected, datetime() AS checked_at"
        )
        record = await result.single()

    if record is None:
        raise RuntimeError("Neo4j returned no connectivity result.")

    return {
        "connected": record["connected"] == 1,
        "checked_at": record["checked_at"].iso_format(),
    }


async def close_neo4j_driver() -> None:
    if get_neo4j_driver.cache_info().currsize:
        driver = get_neo4j_driver()
        await driver.close()
        get_neo4j_driver.cache_clear()
