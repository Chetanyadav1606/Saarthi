"""Alembic migration environment (sync engine from DATABASE_URL_SYNC)."""

import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from alembic import context

# Ensure app package is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlmodel import SQLModel
import app.models  # noqa: F401 — register all models

from app.config import get_settings

config = context.config
if config.config_file_name is not None:
    # Keep loggers that already exist (the app's saarthi.* loggers): alembic runs
    # in-process from init_db and app.db_bootstrap, and the fileConfig default
    # (disable_existing_loggers=True) would silently mute them.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = SQLModel.metadata


def get_url() -> str:
    # app.db_bootstrap (and its tests) can target another database by setting
    # config.attributes["database_url"]; the CLI uses DATABASE_URL_SYNC.
    return config.attributes.get("database_url") or get_settings().DATABASE_URL_SYNC


def run_migrations_offline() -> None:
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    configuration = config.get_section(config.config_ini_section) or {}
    configuration["sqlalchemy.url"] = get_url()
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
