from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from urllib.parse import urlparse

from backend.core.config import get_settings

settings = get_settings()

# Only require SSL for non-localhost connections
parsed = urlparse(settings.database_url)
is_local = parsed.hostname in ("localhost", "127.0.0.1", None)
connect_args = {} if is_local else {"ssl": "require"}

engine = create_async_engine(
    settings.database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
    pool_recycle=300,
)

SessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db():
    async with SessionLocal() as session:
        yield session
