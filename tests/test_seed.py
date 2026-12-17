"""Sample seeding is repeatable and keeps staff client access narrow."""

from sqlalchemy import func, select

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.clients import Client
from app.db.documents import Document
from app.db.session import make_engine, make_session_factory
from app.db.users import User, UserClient
from scripts.seed import seed_sample_data


def test_sample_seed_is_idempotent(tmp_path) -> None:
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    first = seed_sample_data(factory, tmp_path)
    second = seed_sample_data(factory, tmp_path)
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Client)) == 3
        assert session.scalar(select(func.count()).select_from(User)) == 2
        assert session.scalar(select(func.count()).select_from(Document)) == 150
        assert session.scalar(select(func.count()).select_from(UserClient).where(
            UserClient.user_id == session.scalar(select(User.id).where(User.username == "staff")))) == 1
    assert first["clients"] == 3
    assert first["documents"] == 150
    assert second["clients"] == 0
    assert second["users"] == 0
    assert second["documents"] == 0
    assert second["credentials"] == {}
    engine.dispose()
