"""Database persistence and invoice-status tests for the validation engine."""

from datetime import date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.db.audit import AuditLog
from app.db.clients import Client, FinancialYear
from app.db.documents import Document
from app.db.enums import DocumentStatus, InvoiceStatus, ValidationSeverity
from app.db.invoices import Invoice, LineItem
from app.db.validation import ValidationResult
from app.ingest.status import transition_status
from app.validation.engine import validate_invoice
from tests.validation.conftest import seed_invoice


def add_invoice(session, original, *, client=None, sha256="b" * 64, invoice_no="INV/002", status=None):
    """Create a second source and invoice, optionally in another client."""
    client = client or session.get(Client, original.client_id)
    fy_id = original.fy_id
    if client.id != original.client_id:
        fy = FinancialYear(
            client_id=client.id, label="2026-27", start_date=date(2026, 4, 1), end_date=date(2027, 3, 31)
        )
        session.add(fy)
        session.flush()
        fy_id = fy.id
    document = Document(
        client_id=client.id, fy_id=fy_id, original_name="copy.pdf",
        stored_path="unused.pdf", sha256=sha256, mime="application/pdf", size=100,
        status=DocumentStatus.QUEUED,
    )
    session.add(document)
    session.flush()
    invoice = Invoice(
        document_id=document.id, client_id=client.id, fy_id=fy_id,
        supplier_name="Test Supplier", supplier_gstin=original.supplier_gstin,
        buyer_gstin=original.buyer_gstin, invoice_no=invoice_no,
        invoice_no_norm=invoice_no.upper(), invoice_date=original.invoice_date,
        place_of_supply_code=original.place_of_supply_code,
        taxable_total=original.taxable_total, cgst=original.cgst, sgst=original.sgst,
        igst=original.igst, cess=original.cess, round_off=original.round_off,
        grand_total=original.grand_total, status=status or InvoiceStatus.NEEDS_REVIEW,
    )
    session.add(invoice)
    session.flush()
    return invoice


def test_engine_flags_multiple_rules_persists_them_and_sets_review(
    validation_session, validation_settings
) -> None:
    invoice = seed_invoice(
        validation_session,
        supplier_gstin="not-a-gstin",
        invoice_no="BAD#NUMBER",
        invoice_date=date(2027, 4, 1),
        grand_total=Decimal("200.00"),
    )
    results = validate_invoice(validation_session, invoice, settings=validation_settings)
    codes = {result.code for result in results}
    assert {"GSTIN_FORMAT", "INVOICE_NO_FORMAT", "DATE_OUT_OF_FY", "DATE_FUTURE", "GRAND_TOTAL"} <= codes
    assert invoice.status is InvoiceStatus.NEEDS_REVIEW
    saved = list(validation_session.scalars(
        select(ValidationResult).where(ValidationResult.invoice_id == invoice.id)
    ))
    assert len(saved) == len(results)
    assert all(row.expected is not None and row.actual is not None for row in saved)


def test_engine_rerun_replaces_unresolved_results_idempotently(
    validation_session, validation_settings
) -> None:
    invoice = seed_invoice(validation_session, grand_total=Decimal("130.00"))
    first = validate_invoice(validation_session, invoice, settings=validation_settings)
    first_codes = sorted((result.code, result.field, result.message) for result in first)
    first_count = validation_session.scalar(
        select(ValidationResult.id).where(ValidationResult.invoice_id == invoice.id)
    )
    second = validate_invoice(validation_session, invoice, settings=validation_settings)
    second_codes = sorted((result.code, result.field, result.message) for result in second)
    saved = list(validation_session.scalars(
        select(ValidationResult).where(
            ValidationResult.invoice_id == invoice.id,
            ValidationResult.resolved.is_(False),
        )
    ))
    assert first_codes == second_codes
    assert len(saved) == len(second)
    assert first_count is not None


def test_resolved_findings_survive_rerun_while_unresolved_findings_are_replaced(
    validation_session, validation_settings
) -> None:
    invoice = seed_invoice(validation_session, grand_total=Decimal("130.00"))
    validate_invoice(validation_session, invoice, settings=validation_settings)
    finding = validation_session.scalar(select(ValidationResult).where(
        ValidationResult.invoice_id == invoice.id,
        ValidationResult.rule_code == "GRAND_TOTAL",
        ValidationResult.resolved.is_(False),
    ))
    assert finding is not None
    finding.resolved = True
    finding.resolved_at = datetime(2026, 6, 1)
    invoice.grand_total = Decimal("118.00")
    validate_invoice(validation_session, invoice, settings=validation_settings)
    saved = list(validation_session.scalars(select(ValidationResult).where(
        ValidationResult.invoice_id == invoice.id,
        ValidationResult.rule_code == "GRAND_TOTAL",
    )))
    assert len(saved) == 1 and saved[0].resolved is True
    assert saved[0].resolved_at == datetime(2026, 6, 1)
    assert invoice.status is InvoiceStatus.READY


def test_info_only_zero_taxable_line_does_not_block_ready_status(
    validation_session, validation_settings
) -> None:
    invoice = seed_invoice(
        validation_session,
        taxable_total=Decimal("0.00"),
        cgst=Decimal("0.00"),
        sgst=Decimal("0.00"),
        igst=Decimal("0.00"),
        grand_total=Decimal("0.00"),
    )
    invoice.line_items.append(LineItem(
        position=1,
        qty=Decimal(1),
        rate=Decimal(0),
        tax_rate=Decimal(0),
        discount=Decimal("0.00"),
        taxable_value=Decimal("0.00"),
        cgst=Decimal("0.00"),
        sgst=Decimal("0.00"),
        igst=Decimal("0.00"),
        cess=Decimal("0.00"),
    ))
    results = validate_invoice(validation_session, invoice, settings=validation_settings)
    assert [(result.code, result.severity) for result in results] == [
        ("ZERO_TAXABLE_LINE", ValidationSeverity.INFO)
    ]
    assert invoice.status is InvoiceStatus.READY


def test_duplicate_hash_invoice_and_soft_findings_name_earlier_invoice(
    validation_session, validation_settings
) -> None:
    original = seed_invoice(validation_session)
    original.document.sha256 = "b" * 64
    original.invoice_no = "INV/002"
    original.invoice_no_norm = "INV002"
    soft_target = add_invoice(
        validation_session, original, sha256="c" * 64, invoice_no="INV/003"
    )
    candidate = add_invoice(
        validation_session, original, sha256="b" * 64, invoice_no="INV-002"
    )
    results = validate_invoice(validation_session, candidate, settings=validation_settings)
    codes = {result.code for result in results}
    assert {"DUPLICATE_HASH", "DUPLICATE_INVOICE", "DUPLICATE_SOFT"} <= codes
    assert f"invoice #{original.id}" in next(r.message for r in results if r.code == "DUPLICATE_HASH")
    assert f"invoice #{original.id}" in next(r.message for r in results if r.code == "DUPLICATE_INVOICE")
    assert f"invoice #{soft_target.id}" in next(r.message for r in results if r.code == "DUPLICATE_SOFT")


def test_duplicate_scope_does_not_cross_clients(validation_session, validation_settings) -> None:
    original = seed_invoice(validation_session)
    client = Client(
        code="OTHER", name="Other Client", gstin="29AABCT1332L1ZA", state_code="29"
    )
    session = validation_session
    session.add(client)
    session.flush()
    candidate = add_invoice(
        session, original, client=client, sha256=original.document.sha256,
        invoice_no=original.invoice_no,
    )
    results = validate_invoice(session, candidate, settings=validation_settings)
    assert not {"DUPLICATE_HASH", "DUPLICATE_INVOICE", "DUPLICATE_SOFT"} & {
        result.code for result in results
    }


def test_duplicate_number_separator_normalization_and_rerun_stability(
    validation_session, validation_settings
) -> None:
    original = seed_invoice(validation_session)
    original.invoice_no = "INV/001"
    candidate = add_invoice(validation_session, original, invoice_no="inv-001")
    first = validate_invoice(validation_session, candidate, settings=validation_settings)
    second = validate_invoice(validation_session, candidate, settings=validation_settings)
    assert candidate.invoice_no_norm == "INV001"
    assert [item.code for item in first] == [item.code for item in second]
    assert "DUPLICATE_INVOICE" in {item.code for item in second}


def test_rejected_invoice_is_not_a_duplicate_target(validation_session, validation_settings) -> None:
    original = seed_invoice(validation_session, status=InvoiceStatus.REJECTED,
                            rejection_reason="not a purchase")
    candidate = add_invoice(
        validation_session, original, sha256=original.document.sha256,
        invoice_no=original.invoice_no,
    )
    results = validate_invoice(validation_session, candidate, settings=validation_settings)
    assert not {"DUPLICATE_HASH", "DUPLICATE_INVOICE", "DUPLICATE_SOFT"} & {
        result.code for result in results
    }


def test_rejection_requires_reason_and_reopen_is_audited(validation_session) -> None:
    invoice = seed_invoice(validation_session, status=InvoiceStatus.READY)
    with pytest.raises(ValueError, match="rejection reason is required"):
        transition_status(validation_session, invoice, InvoiceStatus.REJECTED)
    transition_status(validation_session, invoice, InvoiceStatus.REJECTED, reason="Not a purchase")
    assert invoice.rejection_reason == "Not a purchase"
    transition_status(validation_session, invoice, InvoiceStatus.NEEDS_REVIEW)
    assert invoice.rejection_reason is None
    records = list(validation_session.scalars(select(AuditLog).where(
        AuditLog.entity_id == str(invoice.id), AuditLog.entity == "invoice"
    )))
    assert [record.new_value for record in records[-2:]] == ["rejected", "needs_review"]
