"""Database persistence and invoice-status tests for the validation engine."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select

from app.db.enums import InvoiceStatus, ValidationSeverity
from app.db.invoices import LineItem
from app.db.validation import ValidationResult
from app.validation.engine import validate_invoice
from tests.validation.conftest import seed_invoice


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
