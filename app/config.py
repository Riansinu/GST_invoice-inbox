"""Application settings loaded from the environment."""

import os
from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the web application and workers."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    secret_key: str = ""
    database_url: str = f"sqlite:///{Path('gst_inbox.db').resolve().as_posix()}"
    data_dir: Path = Path("data")
    max_upload_mb: int = Field(default=20, ge=1)
    session_ttl_seconds: int = Field(default=28_800, ge=60)
    cookie_secure: bool = False
    extractor: str = "regex"
    llm_provider: str = "ollama"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = ""
    ocr_lang: str = "eng"
    watch_dir: Path = Path("watch")
    tesseract_cmd: str = ""
    gst_slabs: str = "0,0.25,3,5,12,18,28,40"
    amount_tolerance: str = "1.00"
    line_amount_tolerance: str = "0.05"
    tax_rate_tolerance: str = "0.05"
    low_ocr_confidence: float = Field(default=50.0, ge=0, le=100)
    worker_poll_seconds: float = Field(default=1.0, gt=0)
    processing_timeout_seconds: int = Field(default=900, ge=1)
    validation_today: date | None = None
    tally_purchase_ledger: str = "Purchase"
    tally_cgst_ledger: str = "Input CGST"
    tally_sgst_ledger: str = "Input SGST"
    tally_igst_ledger: str = "Input IGST"
    tally_roundoff_ledger: str = "Round Off"
    tally_party_ledger: str = "Sundry Creditors"
    tally_cess_ledger: str = "Input Cess"

    @model_validator(mode="after")
    def require_secret_outside_development(self) -> "Settings":
        """Reject insecure empty signing keys in non-development environments."""
        if self.app_env.lower() != "dev" and not self.secret_key.strip():
            raise ValueError("SECRET_KEY must be set outside development mode")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached settings, excluding local dotenv files during tests."""
    running_tests = (
        os.environ.get("APP_ENV", "").lower() == "test"
        or "PYTEST_CURRENT_TEST" in os.environ
    )
    env_file = None if running_tests else ".env"
    return Settings(_env_file=env_file)
