import asyncio
from configparser import ConfigParser
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import Connection, make_url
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


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
_ASYNC_SSL_TO_SSLMODE = {
    "require": "require",
    "true": "require",
    "1": "require",
    "disable": "disable",
    "false": "disable",
    "0": "disable",
    "prefer": "prefer",
    "verify-ca": "verify-ca",
    "verify-full": "verify-full",
}


def _is_postgres_url(raw_url: str) -> bool:
    """Return True if the URL targets PostgreSQL (async or sync driver)."""
    return make_url(raw_url).get_backend_name() == "postgresql"


def _to_sync_postgres_url(raw_url: str) -> str:
    """Convert any PostgreSQL URL (e.g. asyncpg) to postgresql+psycopg2 safely.

    Preserves the original hostname (required for TLS SNI and certificate verification),
    credentials, port, database name, and unrelated query parameters. Translates asyncpg's
    `ssl` query parameter to libpq's `sslmode` and defaults non-local hosts to `sslmode=require`.
    """
    url = make_url(raw_url)
    if url.get_backend_name() != "postgresql":
        return raw_url

    query = dict(url.query)
    raw_ssl = query.pop("ssl", None)
    if "sslmode" not in query:
        if raw_ssl is not None:
            ssl_val = raw_ssl[0] if isinstance(raw_ssl, (tuple, list)) else raw_ssl
            mapped = _ASYNC_SSL_TO_SSLMODE.get(str(ssl_val).strip().lower())
            if mapped:
                query["sslmode"] = mapped
        elif (url.host or "").lower() not in _LOCAL_HOSTS and url.host:
            query["sslmode"] = "require"

    return url.set(drivername="postgresql+psycopg2", query=query).render_as_string(
        hide_password=False
    )


def _postgres_connect_args() -> dict[str, int]:
    """Timeout and TCP keepalive tuning for psycopg2 migrations over remote TLS links."""
    return {
        "connect_timeout": 30,
        "keepalives": 1,
        "keepalives_idle": 30,
        "keepalives_interval": 10,
        "keepalives_count": 5,
    }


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
    raw_url = _resolve_migration_url()
    url = _to_sync_postgres_url(raw_url) if _is_postgres_url(raw_url) else raw_url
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


def run_sync_postgres_migrations(raw_url: str) -> None:
    """Run PostgreSQL migrations synchronously via psycopg2 with TLS + TCP keepalives."""
    sync_url = _to_sync_postgres_url(raw_url)
    connectable = create_engine(
        sync_url,
        poolclass=pool.NullPool,
        connect_args=_postgres_connect_args(),
    )
    try:
        with connectable.connect() as connection:
            do_run_migrations(connection)
    finally:
        connectable.dispose()


async def run_async_migrations(raw_url: str) -> None:
    """Run async SQLite (e.g. sqlite+aiosqlite) or other async dialect migrations."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = raw_url

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode (psycopg2 for PostgreSQL, async for aiosqlite)."""
    raw_url = _resolve_migration_url()
    if _is_postgres_url(raw_url):
        run_sync_postgres_migrations(raw_url)
        return

    parsed = make_url(raw_url)
    if parsed.drivername.endswith("+aiosqlite"):
        asyncio.run(run_async_migrations(raw_url))
        return

    connectable = create_engine(raw_url, poolclass=pool.NullPool)
    try:
        with connectable.connect() as connection:
            do_run_migrations(connection)
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
