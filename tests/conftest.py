"""Environment isolation for all pytest modules and fixtures."""

import os

os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = "test-only-key-not-for-use-outside-tests"

import pytest

from app.config import get_settings


@pytest.fixture(autouse=True)
def clear_cached_settings() -> None:
    """Prevent cached settings from leaking between environment-sensitive tests."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
