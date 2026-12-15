"""Initial Alembic migration upgrade and downgrade checks."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.engine import URL

from app.db.session import make_engine

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_initial_migration_up_and_down(tmp_path: Path) -> None:
    database_file = tmp_path / "migration-check.sqlite3"
    database_url = URL.create("sqlite", database=str(database_file)).render_as_string(
        hide_password=False
    )
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

    command.upgrade(config, "head")
    command.check(config)
    engine = make_engine(database_url)
    migrated_tables = set(inspect(engine).get_table_names())
    expected_tables = {
        "audit_log",
        "clients",
        "documents",
        "financial_years",
        "invoices",
        "line_items",
        "user_clients",
        "users",
        "validation_results",
    }
    assert expected_tables <= migrated_tables
    engine.dispose()

    command.downgrade(config, "base")
    engine = make_engine(database_url)
    remaining_tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
    assert remaining_tables == set()
    engine.dispose()
