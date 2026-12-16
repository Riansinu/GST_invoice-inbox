"""Financial-year date validation."""

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, make_result


def check_date_out_of_fy(invoice: object, context: object) -> list[RuleResult]:
    """Warn when the invoice date falls outside its selected financial year."""
    invoice_date = getattr(invoice, "invoice_date", None)
    start = context.financial_year_start
    end = context.financial_year_end
    if invoice_date is None or start is None or end is None or start <= invoice_date <= end:
        return []
    return [make_result(
        "DATE_OUT_OF_FY", ValidationSeverity.WARNING, "invoice_date",
        f"Invoice date {invoice_date.isoformat()} is outside the selected financial year {start.isoformat()} to {end.isoformat()}.",
        f"{start.isoformat()} through {end.isoformat()}", invoice_date.isoformat(),
    )]
