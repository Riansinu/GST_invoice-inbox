"""Isolated auth test app, users, database, and rate-limit state."""

from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.auth.passwords import hash_password
from app.auth.rate_limit import login_rate_limiter
from app.config import Settings
from app.db.enums import UserRole
from app.db.models import Base
from app.db.session import make_engine, make_session_factory
from app.db.users import User
from app.main import create_app


@dataclass
class AuthContext:
    """Values shared by one auth test's app and seeded accounts."""

    client: TestClient
    session_factory: sessionmaker[Session]
    admin_id: int
    staff_id: int
    inactive_id: int


@pytest.fixture
def auth_context() -> Iterator[AuthContext]:
    """Create a fresh schema and test users for each authentication test."""
    login_rate_limiter.clear()
    engine: Engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        admin = User(
            username="admin@example.invalid",
            password_hash=hash_password("admin-test-password"),
            role=UserRole.ADMIN,
        )
        staff = User(
            username="staff@example.invalid",
            password_hash=hash_password("staff-test-password"),
            role=UserRole.STAFF,
        )
        inactive = User(
            username="inactive@example.invalid",
            password_hash=hash_password("inactive-test-password"),
            role=UserRole.STAFF,
            is_active=False,
        )
        session.add_all([admin, staff, inactive])
        session.commit()
        ids = (admin.id, staff.id, inactive.id)

    settings = Settings(
        _env_file=None,
        app_env="test",
        secret_key="test-only-auth-signing-key",
        session_ttl_seconds=1800,
    )
    app: FastAPI = create_app(settings=settings, session_factory=factory, start_worker=False)
    client = TestClient(app, follow_redirects=False)
    yield AuthContext(client, factory, *ids)
    client.close()
    login_rate_limiter.clear()
    engine.dispose()

