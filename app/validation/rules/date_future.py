"""Future invoice date validation."""

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, make_result


def check_date_future(invoice: object, context: object) -> list[RuleResult]:
    """Reject an invoice date later than the explicit current date in context."""
    invoice_date = getattr(invoice, "invoice_date", None)
    if invoice_date is None or invoice_date <= context.today:
        return []
    return [make_result(
        "DATE_FUTURE", ValidationSeverity.ERROR, "invoice_date",
        f"Invoice date {invoice_date.isoformat()} is after today ({context.today.isoformat()}).",
        f"on or before {context.today.isoformat()}", invoice_date.isoformat(),
    )]
