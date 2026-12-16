"""Fixtures for authenticated upload and client-scope route tests."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.auth.passwords import hash_password
from app.auth.sessions import sign_session
from app.config import Settings
from app.db.clients import Client, FinancialYear
from app.db.documents import Document
from app.db.enums import DocumentStatus, UserRole
from app.db.models import Base
from app.db.session import make_engine, make_session_factory
from app.db.users import User, UserClient
from app.main import create_app


@dataclass
class UploadContext:
    """A member test user, two client workspaces, and an isolated app/database."""

    client: TestClient
    factory: sessionmaker[Session]
    user_id: int
    client_id: int
    outsider_client_id: int
    fy_id: int
    outsider_document_id: int
    settings: Settings
    csrf_token: str


@pytest.fixture
def upload_context(tmp_path: Path) -> Iterator[UploadContext]:
    engine: Engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        user = User(
            username="uploader@example.invalid",
            password_hash=hash_password("test-upload-password"),
            role=UserRole.STAFF,
        )
        client = Client(code="NORTH", name="North Client", gstin="27AAPFU0939F1ZV", state_code="27")
        outsider = Client(code="SOUTH", name="South Client", gstin="29AABCT1332L1ZA", state_code="29")
        session.add_all([user, client, outsider])
        session.flush()
        fy = FinancialYear(
            client_id=client.id,
            label="2026-27",
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
        )
        outsider_fy = FinancialYear(
            client_id=outsider.id,
            label="2026-27",
            start_date=date(2026, 4, 1),
            end_date=date(2027, 3, 31),
        )
        session.add_all([fy, outsider_fy])
        session.flush()
        session.add(UserClient(user_id=user.id, client_id=client.id))
        foreign_document = Document(
            client_id=outsider.id,
            fy_id=outsider_fy.id,
            original_name="private.pdf",
            stored_path=str(tmp_path / "private.pdf"),
            sha256="a" * 64,
            mime="application/pdf",
            size=10,
            status=DocumentStatus.QUEUED,
        )
        session.add(foreign_document)
        session.commit()
        ids = (user.id, client.id, outsider.id, fy.id, foreign_document.id)

    settings = Settings(
        _env_file=None,
        app_env="test",
        secret_key="test-only-upload-session-key",
        data_dir=tmp_path / "data",
        max_upload_mb=1,
    )
    app: FastAPI = create_app(settings=settings, session_factory=factory, start_worker=False)
    client = TestClient(app, follow_redirects=False)
    csrf_token = "known-test-csrf-token"
    client.cookies.set(
        "gst_session",
        sign_session(settings, {"user_id": ids[0], "csrf_token": csrf_token}),
    )
    yield UploadContext(client, factory, *ids, settings, csrf_token)
    client.close()
    engine.dispose()
