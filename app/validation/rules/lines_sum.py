"""Invoice taxable-total reconciliation against line items."""

from decimal import Decimal

from app.db.enums import ValidationSeverity
from app.validation.results import RuleResult, decimal_value, format_money, make_result


def check_lines_sum(invoice: object, context: object) -> list[RuleResult]:
    """Compare the sum of line taxable values with the invoice taxable total."""
    tolerance = Decimal(context.settings.amount_tolerance)
    lines = getattr(invoice, "line_items", ()) or ()
    total = getattr(invoice, "taxable_total", None)
    if not lines or total is None:
        return []
    line_sum = sum((decimal_value(line.taxable_value) for line in lines), Decimal(0))
    invoice_total = decimal_value(total)
    difference = abs(line_sum - invoice_total)
    if difference <= tolerance:
        return []
    return [make_result(
        "LINES_SUM", ValidationSeverity.ERROR, "taxable_total",
        f"Line taxable values total {format_money(line_sum)}; invoice taxable total is {format_money(invoice_total)}, a difference of {format_money(difference)}.",
        format_money(line_sum), format_money(invoice_total),
    )]
