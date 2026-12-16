"""Soft duplicate finding from an optional earlier-match context."""

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, make_result


def check_duplicate_soft(invoice: object, context: object) -> list[RuleResult]:
    """Warn about an earlier same-supplier/date/total invoice with a different number."""
    target = context.duplicate_soft
    if target is None:
        return []
    number = getattr(invoice, "invoice_no", None) or "unknown invoice number"
    return [make_result(
        "DUPLICATE_SOFT", ValidationSeverity.WARNING, "invoice_no",
        f"This invoice has the same supplier, date, and total as earlier {target.description()}, but its invoice number is {number}.",
        "confirm this is a separate invoice", f"invoice number {number}",
    )]
