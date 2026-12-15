"""SQLAlchemy engine and session-factory helpers."""

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import Pool, StaticPool


def make_engine(
    database_url: str, *, echo: bool = False, poolclass: type[Pool] | None = None
) -> Engine:
    """Create an engine with SQLite foreign-key checks enabled per connection."""
    connect_args: dict[str, object] = {}
    engine_options: dict[str, object] = {"echo": echo, "future": True}
    if poolclass is not None:
        engine_options["poolclass"] = poolclass
    if database_url.startswith("sqlite:"):
        connect_args["check_same_thread"] = False
        engine_options["connect_args"] = connect_args
        if database_url in {"sqlite://", "sqlite:///:memory:"}:
            engine_options["poolclass"] = StaticPool
        engine = create_engine(database_url, **engine_options)

        @event.listens_for(engine, "connect")
        def enable_sqlite_foreign_keys(connection: object, _: object) -> None:
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine
    return create_engine(database_url, **engine_options)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a session factory that does not expire committed model values."""
    return sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
