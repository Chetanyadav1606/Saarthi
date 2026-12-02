"""Bring the database to Alembic head, whether it is empty or already migrated.

Usage:  python -m app.db_bootstrap

Why this exists: the early revisions (``20260513_0001`` … ``20260805_0010``)
were written against tables that ``SQLModel.metadata.create_all`` had already
made, so ``alembic upgrade head`` cannot build an empty database. Migration
history is never edited, so instead:

* **Empty database** (no ``alembic_version``, no app tables): ``create_all``
  builds every model table, the database is stamped at ``BASELINE_REVISION``,
  then ``alembic upgrade head`` runs the later revisions. Those are idempotent
  (``IF NOT EXISTS``) and add what only migrations define: the ``pg_trgm``
  extension and the composite/trigram indexes.
* **Migrated database** (has ``alembic_version``): plain ``alembic upgrade head``.
* **Tables but no ``alembic_version``**: refuse. The state is unknown, so a
  human must check it and stamp it explicitly.

Any failure exits non-zero, so CI fails on a broken migration instead of
silently falling back to ``create_all``. Every revision added after
``BASELINE_REVISION`` must stay idempotent, because on a fresh database it runs
on top of ``create_all``.
"""

from __future__ import annotations

import os
import sys

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlmodel import SQLModel

from app.config import get_settings

# Last revision whose objects are all defined by the models. Revisions after
# this one are idempotent and run on top of create_all.
BASELINE_REVISION = "20260805_0010"

_ALEMBIC_INI = os.path.join(os.path.dirname(__file__), "..", "alembic.ini")


def _alembic_config(database_url: str) -> Config:
    cfg = Config(_ALEMBIC_INI)
    cfg.set_main_option("script_location", os.path.join(os.path.dirname(_ALEMBIC_INI), "alembic"))
    cfg.attributes["database_url"] = database_url  # read by alembic/env.py
    return cfg


def bootstrap(database_url_sync: str | None = None) -> str:
    """Run the bootstrap and return which path was taken ("created" or "upgraded").

    ``database_url_sync`` defaults to ``DATABASE_URL_SYNC``; tests pass a scratch DB.
    """
    import app.models  # noqa: F401 — register every model with SQLModel metadata

    url = database_url_sync or get_settings().DATABASE_URL_SYNC
    engine = create_engine(url)
    try:
        tables = set(inspect(engine).get_table_names(schema="public"))
        cfg = _alembic_config(url)

        if "alembic_version" in tables:
            with engine.connect() as conn:
                has_version = conn.execute(text("SELECT count(*) FROM alembic_version")).scalar() > 0
            if not has_version:
                raise SystemExit(
                    "alembic_version is empty; stamp the database explicitly after checking its schema."
                )
            command.upgrade(cfg, "head")
            return "upgraded"

        app_tables = tables & set(SQLModel.metadata.tables)
        if app_tables:
            raise SystemExit(
                f"Database has {len(app_tables)} app tables but no alembic_version. "
                "Check the schema, then run `alembic stamp <revision>` before bootstrapping."
            )

        SQLModel.metadata.create_all(engine)
        command.stamp(cfg, BASELINE_REVISION)
        command.upgrade(cfg, "head")
        return "created"
    finally:
        engine.dispose()


def main() -> int:
    path = bootstrap()
    print(f"Database bootstrap complete ({path}); at Alembic head.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
