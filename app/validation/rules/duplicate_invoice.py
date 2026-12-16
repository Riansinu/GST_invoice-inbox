"""Duplicate invoice-number finding from an optional earlier-match context."""

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, make_result


def check_duplicate_invoice(invoice: object, context: object) -> list[RuleResult]:
    """Report an earlier invoice with the same client, FY, supplier, and normalized number."""
    target = context.duplicate_invoice
    if target is None:
        return []
    current = getattr(invoice, "invoice_no", None) or ""
    return [make_result(
        "DUPLICATE_INVOICE", ValidationSeverity.ERROR, "invoice_no",
        f"Invoice number {current} was already used by earlier {target.description()}.",
        "a new invoice number for this supplier and financial year", current,
    )]
