"""Alembic environment using the application's metadata and SQLite setup."""

from logging.config import fileConfig
from typing import Any

from alembic import context
from sqlalchemy.pool import NullPool

from app.db import models  # noqa: F401  (register model tables in metadata)
from app.db.base import Base
from app.db.session import make_engine
from app.db.types import Money, RateOrQuantity

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def render_item(type_: str, item: object, autogen_context: Any) -> str | bool:
    """Render custom exact-decimal types as portable migration imports."""
    if type_ == "type" and isinstance(item, (Money, RateOrQuantity)):
        autogen_context.imports.add("from app.db.types import Money, RateOrQuantity")
        return f"{type(item).__name__}()"
    return False


def run_migrations_offline() -> None:
    """Generate SQL without opening a DBAPI connection."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations using the same connection safeguards as the app."""
    engine = make_engine(config.get_main_option("sqlalchemy.url"), poolclass=NullPool)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_item=render_item,
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
