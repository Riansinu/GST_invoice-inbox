"""Evaluate pure GST validation rules and persist their current findings."""

from collections.abc import Callable

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.audit.writer import write_audit
from app.config import Settings
from app.db.clients import Client, FinancialYear
from app.db.enums import InvoiceStatus, ValidationSeverity
from app.db.invoices import Invoice
from app.db.validation import ValidationResult
from app.validation.duplicates import duplicate_targets
from app.validation.results import RuleResult, ValidationContext
from app.validation.rules.buyer_gstin_mismatch import check_buyer_gstin_mismatch
from app.validation.rules.date_future import check_date_future
from app.validation.rules.date_out_of_fy import check_date_out_of_fy
from app.validation.rules.duplicate_hash import check_duplicate_hash
from app.validation.rules.duplicate_invoice import check_duplicate_invoice
from app.validation.rules.duplicate_soft import check_duplicate_soft
from app.validation.rules.grand_total import check_grand_total
from app.validation.rules.gstin_checksum import check_gstin_checksum
from app.validation.rules.gstin_format import check_gstin_format
from app.validation.rules.gstin_state_unknown import check_gstin_state_unknown
from app.validation.rules.invoice_no_format import check_invoice_no_format
from app.validation.rules.line_total import check_line_total
from app.validation.rules.lines_sum import check_lines_sum
from app.validation.rules.missing_field import check_missing_field
from app.validation.rules.round_off_large import check_round_off_large
from app.validation.rules.state_pos_mismatch import check_state_pos_mismatch
from app.validation.rules.tax_rate_slab import check_tax_rate_slab
from app.validation.rules.tax_split_inter import check_tax_split_inter
from app.validation.rules.tax_split_intra import check_tax_split_intra
from app.validation.rules.tax_split_mixed import check_tax_split_mixed
from app.validation.rules.tax_sum import check_tax_sum

Rule = Callable[[object, ValidationContext], list[RuleResult]]
RULES: tuple[Rule, ...] = (
    check_gstin_format,
    check_gstin_checksum,
    check_gstin_state_unknown,
    check_state_pos_mismatch,
    check_tax_split_mixed,
    check_tax_split_intra,
    check_tax_split_inter,
    check_tax_rate_slab,
    check_line_total,
    check_lines_sum,
    check_tax_sum,
    check_grand_total,
    check_round_off_large,
    check_duplicate_hash,
    check_duplicate_invoice,
    check_duplicate_soft,
    check_date_out_of_fy,
    check_date_future,
    check_invoice_no_format,
    check_buyer_gstin_mismatch,
    check_missing_field,
)


def evaluate_invoice(invoice: object, context: ValidationContext) -> list[RuleResult]:
    """Run every pure rule in stable order and return all findings."""
    results: list[RuleResult] = []
    for rule in RULES:
        results.extend(rule(invoice, context))
    return results


def validate_invoice(
    session: Session,
    invoice: Invoice,
    *,
    settings: Settings,
) -> list[RuleResult]:
    """Replace unresolved findings, preserve resolved history, and set invoice status."""
    client = session.get(Client, invoice.client_id)
    financial_year = session.get(FinancialYear, invoice.fy_id)
    matches = duplicate_targets(session, invoice)
    context = ValidationContext(
        settings=settings,
        client_gstin=client.gstin if client else None,
        financial_year_start=financial_year.start_date if financial_year else None,
        financial_year_end=financial_year.end_date if financial_year else None,
        **matches,
    )
    results = evaluate_invoice(invoice, context)
    session.execute(
        delete(ValidationResult).where(
            ValidationResult.invoice_id == invoice.id,
            ValidationResult.resolved.is_(False),
        )
    )
    session.add_all(
        ValidationResult(
            invoice_id=invoice.id,
            rule_code=result.code,
            severity=result.severity,
            field=result.field,
            message=result.message,
            expected=result.expected,
            actual=result.actual,
            resolved=False,
        )
        for result in results
    )
    blocks_ready = any(
        result.severity in {ValidationSeverity.ERROR, ValidationSeverity.WARNING}
        for result in results
    )
    next_status = InvoiceStatus.NEEDS_REVIEW if blocks_ready else InvoiceStatus.READY
    previous_status = invoice.status
    if previous_status != next_status:
        write_audit(
            session, user_id=None, client_id=invoice.client_id,
            entity="invoice", entity_id=str(invoice.id), action="validation_status",
            field="status", old=previous_status.value, new=next_status.value,
        )
        invoice.status = next_status
    session.flush()
    return results
