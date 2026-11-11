"""Alembic migration environment.

Guards against running destructive migrations against the hosted Supabase
Postgres: ``upgrade``/``downgrade`` are refused when the target host matches
``*.supabase.co`` or ``*.pooler.supabase.com`` unless ``ALEMBIC_ALLOW_PROD=1``
is set. ``stamp`` and ``revision`` (metadata-only) remain allowed so the
baseline can be stamped on production per the rollout plan (S5).
"""

import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import get_settings
from app.core.database import is_production_host
from app.models.base import Base

# The Alembic Config object, which provides access to alembic.ini values.
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# Import model modules here so autogenerate can see them (Phase 3):
# from app.models import albaran, user  # noqa: F401

# The app reads its DB URL from the environment; never hardcode secrets here.
config.set_main_option("sqlalchemy.url", get_settings().database_url)


def _is_destructive_command() -> bool:
    """True when the alembic invocation would run migration scripts (DDL)."""
    return any(arg in {"upgrade", "downgrade"} for arg in sys.argv)


def _allow_prod() -> bool:
    return os.getenv("ALEMBIC_ALLOW_PROD", "") == "1"


def _assert_not_production(url: str) -> None:
    if is_production_host(url) and _is_destructive_command() and not _allow_prod():
        raise RuntimeError(
            "Refusing to run destructive Alembic migrations against production "
            "Supabase. Use `alembic stamp` for the metadata-only baseline, or "
            "set ALEMBIC_ALLOW_PROD=1 to explicitly override."
        )


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    _assert_not_production(url)
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    url = config.get_main_option("sqlalchemy.url")
    _assert_not_production(url)

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
