"""Fresh metadata-created in-memory database fixture for every test."""

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.db.models import Base
from app.db.session import make_engine, make_session_factory


@pytest.fixture
def db_engine() -> Engine:
    """Create a fresh SQLite in-memory schema from ORM metadata per test."""
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db_session(db_engine: Engine) -> Session:
    """Provide a session bound to the test's isolated in-memory database."""
    factory = make_session_factory(db_engine)
    with factory() as session:
        yield session
