
import asyncio
from logging.config import fileConfig
from typing import cast

from alembic import context
from alembic.config import Config
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from backend.core.config import get_settings
from backend.database.base import Base
from backend.database.models import (
    Analysis,
    Case,
    CaseAccess,
    Conversation,
    Document,
    DocumentChunk,
    User,
)

config: Config = context.config
settings = get_settings()

# Preserve the asynchronous PostgreSQL driver.
database_url = settings.database_url

# Support URLs written as postgresql:// by normalizing them
# to the asyncpg driver.
if database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://",
        "postgresql+asyncpg://",
        1,
    )

# Escape percent signs for Alembic's ConfigParser.
config.set_main_option(
    "sqlalchemy.url",
    database_url.replace("%", "%%"),
)

if config.config_file_name:
    fileConfig(cast(str, config.config_file_name))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    configuration = config.get_section(
        config.config_ini_section
    )
    assert configuration is not None

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    try:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())

