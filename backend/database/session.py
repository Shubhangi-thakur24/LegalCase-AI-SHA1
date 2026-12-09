from __future__ import annotations

import asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import Pool
from urllib.parse import urlparse

from backend.core.config import get_settings

settings = get_settings()

# Only require SSL for non-localhost connections
parsed = urlparse(settings.database_url)
is_sqlite = settings.database_url.startswith("sqlite")
is_local = parsed.hostname in ("localhost", "127.0.0.1", None)

if is_sqlite:
    connect_args = {"check_same_thread": False}
else:
    # Disable prepared statement caching for Supabase/PgBouncer poolers and set resilient timeouts
    connect_args = {
        "statement_cache_size": 0,
        "prepared_statement_cache_size": 0,
        "command_timeout": 30,
        "timeout": 15,
    }
    if not is_local:
        connect_args["ssl"] = "require"

# Strip query parameters unsupported by asyncpg (e.g. ssl, sslmode, pgbouncer, channel_binding)
database_url = settings.database_url
if "?" in database_url:
    from urllib.parse import parse_qsl, urlencode, urlunparse
    _strip_params = {"ssl", "sslmode", "pgbouncer", "channel_binding", "connect_timeout"}
    query_params = [(k, v) for k, v in parse_qsl(parsed.query) if k.lower() not in _strip_params]
    database_url = urlunparse(parsed._replace(query=urlencode(query_params)))

engine_kwargs = {
    "connect_args": connect_args,
    "pool_pre_ping": True,
    "pool_recycle": getattr(settings, "db_pool_recycle", 300),
    "pool_reset_on_return": "rollback",
}
if not is_sqlite:
    engine_kwargs.update({
        "pool_size": getattr(settings, "db_pool_size", 20),
        "max_overflow": getattr(settings, "db_max_overflow", 10),
        "pool_timeout": getattr(settings, "db_pool_timeout", 10),
        "pool_use_lifo": True,
    })

engine = create_async_engine(database_url, **engine_kwargs)

SessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

def get_db_pool_metrics() -> dict:
    """Return database connection pool metrics."""
    pool: Pool = engine.pool
    return {
        "pool_size": pool.size(),
        "checked_in_connections": pool.checkedin(),
        "checked_out_connections": pool.checkedout(),
        "overflow": pool.overflow(),
        "total_active": pool.size() + pool.overflow(),
    }


async def get_db():
    session = SessionLocal()
    try:
        yield session
    except BaseException:
        try:
            await asyncio.shield(session.rollback())
        except Exception:
            pass
        raise
    finally:
        # Shield close from task cancellation so asyncpg sends a clean Terminate packet
        try:
            await asyncio.shield(session.close())
        except Exception:
            pass
