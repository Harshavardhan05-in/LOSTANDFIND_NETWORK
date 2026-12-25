import asyncio
from configparser import ConfigParser
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config import settings
from app.models import Base

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging when sections exist.
if config.config_file_name is not None:
    _ini_parser = ConfigParser()
    _ini_parser.read(config.config_file_name)
    if _ini_parser.has_section("formatters") and _ini_parser.has_section("handlers"):
        fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
target_metadata = Base.metadata


# Default placeholder URL from alembic.ini (used only to detect whether a caller explicitly overrode it).
_INI_DEFAULT_URL = "postgresql+asyncpg://findnest:findnest_dev@localhost:5432/findnest"


def _resolve_migration_url() -> str:
    """Resolve Alembic target URL safely without exposing credentials.

    Precedence:
    1. Explicit `-x db_url=...` command-line override.
    2. Explicit `config.set_main_option("sqlalchemy.url", ...)` when different from the ini default.
    3. Application `settings.DATABASE_URL`.
    """
    x_args = context.get_x_argument(as_dictionary=True)
    x_url = (x_args.get("db_url") or "").strip()
    if x_url:
        return x_url

    configured_url = (config.get_main_option("sqlalchemy.url") or "").strip()
    if configured_url and configured_url != _INI_DEFAULT_URL:
        return configured_url

    return settings.DATABASE_URL


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = _resolve_migration_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine
    and associate a connection with the context.
    """
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = _resolve_migration_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
