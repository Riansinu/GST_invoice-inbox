"""Isolated validation settings and invoice factories."""

from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config import Settings
from app.db.clients import Client, FinancialYear
from app.db.documents import Document
from app.db.enums import DocumentStatus, InvoiceStatus
from app.db.invoices import Invoice
from app.db.models import Base
from app.db.session import make_engine, make_session_factory
from app.validation.results import ValidationContext


@pytest.fixture
def validation_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        secret_key="test-only-validation-key",
        validation_today=date(2026, 6, 1),
    )


@pytest.fixture
def invoice_factory():
    def make_invoice(**overrides):
        values = {
            "id": 1,
            "client_id": 1,
            "fy_id": 1,
            "supplier_gstin": "27AAPFU0939F1ZV",
            "buyer_gstin": "27AAPFU0939F1ZV",
            "invoice_no": "INV/001",
            "invoice_no_norm": "INV001",
            "invoice_date": date(2026, 5, 1),
            "place_of_supply_code": "27",
            "taxable_total": Decimal("100.00"),
            "cgst": Decimal("9.00"),
            "sgst": Decimal("9.00"),
            "igst": Decimal("0.00"),
            "cess": Decimal("0.00"),
            "round_off": Decimal("0.00"),
            "grand_total": Decimal("118.00"),
            "line_items": [],
            "document": SimpleNamespace(sha256="hash-001"),
            "status": InvoiceStatus.NEEDS_REVIEW,
        }
        values.update(overrides)
        return SimpleNamespace(**values)

    return make_invoice


@pytest.fixture
def validation_context(validation_settings: Settings) -> ValidationContext:
    return ValidationContext(
        settings=validation_settings,
        client_gstin="27AAPFU0939F1ZV",
        financial_year_start=date(2026, 4, 1),
        financial_year_end=date(2027, 3, 31),
        today=date(2026, 6, 1),
    )


@pytest.fixture
def validation_session():
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


def seed_invoice(session, **overrides) -> Invoice:
    """Add the client, FY, source document, and invoice required by engine tests."""
    client = Client(
        code="VTEST", name="Validation Test Client", gstin="27AAPFU0939F1ZV", state_code="27"
    )
    session.add(client)
    session.flush()
    financial_year = FinancialYear(
        client_id=client.id,
        label="2026-27",
        start_date=date(2026, 4, 1),
        end_date=date(2027, 3, 31),
    )
    session.add(financial_year)
    session.flush()
    document = Document(
        client_id=client.id,
        fy_id=financial_year.id,
        original_name="invoice.pdf",
        stored_path=str(Path.cwd() / "synthetic-validation.pdf"),
        sha256="a" * 64,
        mime="application/pdf",
        size=100,
        status=DocumentStatus.QUEUED,
    )
    session.add(document)
    session.flush()
    invoice = Invoice(
        document_id=document.id,
        client_id=client.id,
        fy_id=financial_year.id,
        supplier_gstin="27AAPFU0939F1ZV",
        buyer_gstin=client.gstin,
        invoice_no="INV/001",
        invoice_no_norm="INV001",
        invoice_date=date(2026, 5, 1),
        place_of_supply_code="27",
        taxable_total=Decimal("100.00"),
        cgst=Decimal("9.00"),
        sgst=Decimal("9.00"),
        igst=Decimal("0.00"),
        cess=Decimal("0.00"),
        round_off=Decimal("0.00"),
        grand_total=Decimal("118.00"),
        status=InvoiceStatus.NEEDS_REVIEW,
    )
    for key, value in overrides.items():
        setattr(invoice, key, value)
    session.add(invoice)
    session.flush()
    return invoice
