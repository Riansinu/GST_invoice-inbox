"""Smoke test for the initial health endpoint."""

import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app


def test_health_returns_ok() -> None:
    response = TestClient(create_app()).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"]


def test_request_id_is_returned_and_logged(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="gst_inbox.request"):
        response = TestClient(create_app()).get("/health", headers={"X-Request-ID": "trace-123"})

    assert response.headers["X-Request-ID"] == "trace-123"
    request_log = next(record for record in caplog.records if record.name == "gst_inbox.request")
    assert request_log.request_id == "trace-123"


def test_empty_secret_is_allowed_in_development() -> None:
    settings = Settings(app_env="dev", secret_key="")

    assert settings.secret_key == ""


def test_empty_secret_is_rejected_outside_development() -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY must be set outside development mode"):
        Settings(app_env="production", secret_key="")
