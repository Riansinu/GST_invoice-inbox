"""Smoke test for the initial health endpoint."""

import json
import logging
from io import StringIO

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.main import JsonFormatter, create_app


def test_health_returns_ok() -> None:
    response = TestClient(create_app(start_worker=False)).get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "unhealthy"
    assert response.json()["database"]["available"] is True
    assert response.json()["worker"]["running"] is False
    assert response.json()["extractor"]["mode"] == "regex"
    assert set(response.json()["tesseract"]) == {"available", "version", "message"}
    if not response.json()["tesseract"]["available"]:
        assert "Tesseract not found at" in response.json()["tesseract"]["message"]
    assert response.headers["X-Request-ID"]


def test_request_id_is_returned_and_logged() -> None:
    stream = StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    request_logger = logging.getLogger("gst_inbox.request")
    request_logger.addHandler(handler)
    try:
        response = TestClient(create_app(start_worker=False)).get("/health", headers={"X-Request-ID": "trace-123"})
    finally:
        request_logger.removeHandler(handler)

    assert response.headers["X-Request-ID"] == "trace-123"
    request_log = json.loads(stream.getvalue())
    assert request_log["request_id"] == "trace-123"


def test_empty_secret_is_allowed_in_development() -> None:
    settings = Settings(_env_file=None, app_env="dev", secret_key="")

    assert settings.secret_key == ""


def test_empty_secret_is_rejected_outside_development() -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY must be set outside development mode"):
        Settings(_env_file=None, app_env="prod", secret_key="")


def test_factory_rejects_empty_secret_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("SECRET_KEY", "")
    get_settings.cache_clear()

    with pytest.raises(ValidationError, match="SECRET_KEY must be set outside development mode"):
        create_app()


def test_main_module_has_no_import_time_app_instance() -> None:
    from app import main as main_module

    assert not hasattr(main_module, "app")
