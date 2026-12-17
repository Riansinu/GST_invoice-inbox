"""Apply Alembic migrations using the configured database URL."""

from alembic import command
from alembic.config import Config


def main() -> None:
    from app.config import get_settings

    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
    command.upgrade(config, "head")


if __name__ == "__main__":
    main()
