"""Smoke test for the initial health endpoint."""

import json
import logging
from io import StringIO

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import JsonFormatter, create_app


def test_health_returns_ok() -> None:
    response = TestClient(create_app()).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"]


def test_request_id_is_returned_and_logged() -> None:
    stream = StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    request_logger = logging.getLogger("gst_inbox.request")
    request_logger.addHandler(handler)
    try:
        response = TestClient(create_app()).get("/health", headers={"X-Request-ID": "trace-123"})
    finally:
        request_logger.removeHandler(handler)

    assert response.headers["X-Request-ID"] == "trace-123"
    request_log = json.loads(stream.getvalue())
    assert request_log["request_id"] == "trace-123"


def test_empty_secret_is_allowed_in_development() -> None:
    settings = Settings(app_env="dev", secret_key="")

    assert settings.secret_key == ""


def test_empty_secret_is_rejected_outside_development() -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY must be set outside development mode"):
        Settings(app_env="production", secret_key="")
